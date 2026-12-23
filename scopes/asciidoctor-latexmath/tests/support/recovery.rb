# frozen_string_literal: true

require "digest"
require "fileutils"
require "json"
require "shellwords"
require "tmpdir"

# Installed consumer. Keep the real SystemRunner and observe Process.spawn,
# including attempts that never reach an executable.
class RecoveryProbe
  TARGET = "images/equation.pdf"
  CACHE = ".asciidoctor/latexmath"

  def initialize
    @real = ENV.fetch("PATH").split(File::PATH_SEPARATOR).map { |dir| File.join(dir, "pdflatex") }.find { |path| File.executable?(path) }
    raise "pdflatex unavailable" unless @real
    Dir.mkdir("Tool Kit")
    @compiler = File.expand_path("Tool Kit/pdflatex")
    @logger = Asciidoctor::MemoryLogger.new
    Asciidoctor::LoggerManager.logger = @logger
    @attempts = TracePoint.new(:c_call, :call) { |e| @calls += 1 if e.method_id == :spawn && e.self == Process }
  end

  def histories(inputs)
    select_tool("ok")
    raise "seed was not rendered" unless request("cold", "abort", 1) == ["render", "-", 1, 1, 1]
    inputs.map do |scenario, fault, policy|
      Dir.mktmpdir do |dir|
        FileUtils.cp_r(CACHE, File.join(dir, "seed"))
        Dir.chdir(dir) do
          prepare(scenario)
          events = [fault, "ok", "missing"].map.with_index do |tool, step|
            select_tool(tool)
            File.binwrite(TARGET, "stale") if step == 2
            request(scenario, policy, step)
          end
          [scenario, fault, policy, events]
        end
      end
    end
  end

  private

  def select_tool(tool)
    File.unlink(@compiler) if File.symlink?(@compiler)
    File.symlink(@real, @compiler) if tool == "ok"
    File.symlink("/usr/bin/false", @compiler) if tool == "exit"
  end

  # The ordered FR-011 encoding, independent of the gem's CacheKey.
  def key(scenario)
    argv = ["argv", @compiler]
    argv << "-synctex=0" if scenario == "changed"
    argv.concat(%w[-interaction=nonstopmode -halt-on-error -file-line-error -no-shell-escape])
    sha = Digest::SHA256
    fields = [sha.hexdigest("x^2"), "pdf", sha.hexdigest(""), sha.hexdigest("12pt"), "-", "block", "pdflatex", argv]
    sha.hexdigest(["latexmath-cache-v2", Asciidoctor::Latexmath::VERSION, sha.hexdigest(JSON.generate(fields))].join("\n"))
  end

  def prepare(scenario)
    Dir.mkdir("images")
    return if scenario == "cold"

    Dir.mkdir(".asciidoctor")
    File.rename("seed", CACHE)
    entry = File.join(CACHE, key("warm"))
    metadata = File.join(entry, "metadata.json")
    artifact = File.join(entry, "artifact")
    FileUtils.cp(artifact, TARGET) if scenario == "warm"
    File.binwrite(TARGET, "previous") unless ["absent", "warm"].include?(scenario)
    File.unlink(metadata) if scenario == "orphan"
    File.binwrite(artifact, "damage") if scenario == "damaged"
    File.write(metadata, "[]") if scenario == "malformed"
  end

  def snapshot
    Dir.glob("#{CACHE}/**/*", File::FNM_DOTMATCH).sort.filter_map do |path|
      next unless File.file?(path) && !path.end_with?(".lock")
      [path, Digest::SHA256.file(path).hexdigest]
    end.to_h
  end

  def request(scenario, policy, step)
    bypass = scenario == "bypass" && step < 2
    command = [@compiler]
    command << "-halt-on-error" unless step == 2
    command << "-synctex=0" if scenario == "changed"
    attributes = {"imagesdir" => "images", "latexmath-pdflatex" => Shellwords.join(command),
                  "latexmath-format" => "pdf", "latexmath-on-error" => policy}
    source = "[latexmath#{"%nocache" if bypass}, cache=true, target=equation]\n++++\nx^2\n++++\n\nStill here."
    previous = snapshot
    handle = File.open(TARGET, "rb") if File.file?(TARGET)
    original = handle&.read
    @calls = 0
    @logger.clear
    Asciidoctor::Latexmath.reset_render_counters!
    kind, reason = result(source, attributes)
    raise "in-place update" if handle && handle.pread(original.bytesize, 0) != original
    replaced = File.file?(TARGET) && (!handle || !File.identical?(handle, TARGET))
    current = snapshot
    written = previous != current
    if ["hit", "render"].include?(kind)
      raise "not a PDF" unless File.binread(TARGET, 5) == "%PDF-"
      if bypass
        raise "cache bypass wrote files" if written
      else
        check_entry(scenario, previous, current)
      end
    elsif written || replaced || (handle && !File.file?(TARGET))
      raise "published failure"
    end
    raise "wrong successful render count" unless Asciidoctor::Latexmath.render_invocations == ((kind == "render") ? 1 : 0)
    [kind, reason, @calls, replaced ? 1 : 0, written ? 1 : 0]
  ensure
    handle&.close
  end

  def check_entry(scenario, previous, current)
    id = key(scenario)
    artifact = "#{CACHE}/#{id}/artifact"
    metadata = "#{CACHE}/#{id}/metadata.json"
    raise "unexpected cache change" unless current.except(artifact, metadata) == previous.except(artifact, metadata)
    bytes = File.binread(TARGET)
    raise "wrong PDF" unless bytes == File.binread(artifact)
    record = JSON.parse(File.read(metadata))
    raise "invalid metadata" unless record.values_at("key", "version", "format", "entry_type", "size_bytes", "checksum") ==
      [id, 1, "pdf", "block", bytes.bytesize, "sha256:#{Digest::SHA256.hexdigest(bytes)}"]
  end

  def result(source, attributes)
    html = @attempts.enable { Asciidoctor.convert(source, safe: :safe, attributes: attributes) }
    raise "lost continuation" unless html.include?("Still here.")
    image = html.include?('src="images/equation.pdf"')
    errors = @logger.messages.select { |row| row[:severity] == :ERROR }
    if html.include?('data-latex-error="1"')
      line = html[/^Error: (.*?)\n+Command:/m, 1]
      raise "missing error log" unless line && !image && errors.one? && errors.first[:message].include?(line)
      ["log", reason(line)]
    else
      raise "missing success" unless image && errors.empty?
      [@calls.zero? ? "hit" : "render", "-"]
    end
  rescue Asciidoctor::Latexmath::StageFailureError => e
    ["abort", reason(e.message)]
  end

  def reason(line)
    return "exit" if line.start_with?("pdflatex exited with status 1") && !line.include?("not found")
    return "missing" if line.include?("#{@compiler}\nhint: install") && line.include?("path") &&
      !line.match?(/-halt-on-error|-synctex|-output-directory/)
    "unidentified"
  end
end
