# frozen_string_literal: true

require "asciidoctor-latexmath"
require "digest"
require "json"

RSpec.describe "Effective render values" do
  around do |example|
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        @runner = SpecSupport::FakeCommandRunner.new
        Asciidoctor::Latexmath::CommandRunner.with_backend(@runner) { example.run }
      end
    end
  end

  def render(text, header = "latexmath", attrs = {})
    options = {"imagesdir" => "images", "latexmath-format" => "pdf", "latexmath-artifacts-dir" => "debug"}
    convert_with_extension("[#{header}]\n++++\n#{text}\n++++", attributes: options.merge(attrs))
  end

  def pdf(text, preamble = "")
    html = render(text, "latexmath,keep-artifacts=true", "latexmath-preamble" => preamble)
    expect(html).to include(%(data-latex-original="#{text}"))
    html.match(/src="([^"]+\.pdf)"/)[1]
  end

  {
    "content" => [["x\ny", ""], ["x\n\uFEFFy", ""]],
    "preamble" => [["x", "%a\n%b"], ["x", "%a\n\uFEFF%b"]]
  }.each do |field, inputs|
    {"plain" => inputs, "marked" => inputs.reverse}.each do |first, ordered|
      it "distinguishes multiline #{field} with #{first} first and reuses both" do
        targets = ordered.map { |pair| pdf(*pair) }
        expect(targets.uniq.size).to eq(2)
        expect(@runner.commands.size).to eq(2)
        metadata = Dir[".asciidoctor/latexmath/*/metadata.json"].map { |path| JSON.parse(File.read(path)) }
        hashes = ordered.map { |text, preamble| Digest::SHA256.hexdigest((field == "content") ? text : preamble) }
        expect(metadata.map { |entry| entry.fetch("#{field}_hash") }).to match_array(hashes)
        expect(Dir["debug/*.tex"].count { |path| File.read(path).include?("\uFEFF") }).to eq(1)
        targets.each { |path| File.unlink(path) }
        expect(ordered.map { |pair| pdf(*pair) }).to eq(targets)
        expect(targets.all? { |path| File.file?(path) }).to be(true)
        expect(@runner.commands.size).to eq(2)
      end
    end
  end

  it "drops only the initial BOM from identity and compiler input" do
    text = "x\n\uFEFFy"
    preamble = "%a\n\uFEFF%b"
    first = pdf("\uFEFF#{text}", "\uFEFF#{preamble}")
    tex = File.read(Dir["debug/*.tex"].fetch(0))
    expect(tex).to include(text, preamble)
    expect(tex.count("\uFEFF")).to eq(2)
    expect(pdf(text, preamble)).to eq(first)
    expect(@runner.commands.size).to eq(1)
  end

  it "does not reuse the ambiguous 3.0.0 cache namespace" do
    # An older build could store the marked artifact under the plain key.
    text = "x\ny"
    file = pdf(text)
    directory = Dir[".asciidoctor/latexmath/*/metadata.json"].fetch(0)
    metadata = JSON.parse(File.read(directory))
    sha = Digest::SHA256
    argv = %w[argv pdflatex -interaction=nonstopmode -halt-on-error -file-line-error -no-shell-escape]
    fields = [sha.hexdigest(text), "pdf", sha.hexdigest(""), sha.hexdigest("12pt"), "-", "block", "pdflatex", argv]
    key = sha.hexdigest(["latexmath-cache-v2", "3.0.0", sha.hexdigest(JSON.generate(fields))].join("\n"))
    old = File.join(".asciidoctor/latexmath", key)
    File.rename(File.dirname(directory), old) unless File.dirname(directory) == old
    bytes = "%PDF-FAKE marked\n"
    File.binwrite(File.join(old, "artifact"), bytes)
    metadata.update("key" => key, "size_bytes" => bytes.bytesize, "checksum" => "sha256:#{sha.hexdigest(bytes)}")
    File.write(File.join(old, "metadata.json"), JSON.generate(metadata))
    File.unlink(file)
    2.times { expect(pdf(text)).to eq(file) }
    expect(@runner.commands.size).to eq(2)
    expect(File.binread(file)).not_to eq(bytes)
    expect(File.binread(File.join(old, "artifact"))).to eq(bytes)
  end

  %w[cache nocache keep-artifacts latexmath-cache latexmath-keep-artifacts].each do |key|
    it "rejects invalid #{key} before any command or file" do
      attrs = {"latexmath-on-error" => "log"}
      header = "latexmath"
      if key.start_with?("latexmath-")
        attrs[key] = "invalid"
      else
        header += ",#{key}=invalid"
        attrs["latexmath-keep-artifacts"] = "true"
      end
      expect { render("x", header, attrs) }.to raise_error(Asciidoctor::Latexmath::UnsupportedValueError) do |e|
        expect(e.message).to include("unsupported attribute: '#{key}=invalid'", "supported: 0, 1, false, no, off, on, true, yes", "hint: set #{key} to true or false")
      end
      expect(@runner.commands).to be_empty
      expect(Dir.children(".")).to be_empty
    end
  end

  it "ignores shadowed booleans but honors the selected switches" do
    attrs = {"latexmath-cache" => "invalid", "latexmath-keep-artifacts" => "invalid"}
    render("a", "latexmath%nocache,cache=invalid,options=keep-artifacts", attrs)
    expect(Dir["debug/*.tex"].size).to eq(1)
    expect(File).not_to exist(".asciidoctor")
    render("b", "latexmath,cache=YES,nocache=invalid,keep-artifacts=off,options=keep-artifacts", attrs)
    expect(Dir["debug/*.tex"].size).to eq(1)
    expect(Dir[".asciidoctor/latexmath/*/metadata.json"].size).to eq(1)
  end

  ["true", " YES ", "On", "1", "", "false", "No", "OFF", "0"].each do |value|
    it "keeps the boolean spelling #{value.inspect}" do
      render("x", "latexmath", "latexmath-cache" => value, "latexmath-keep-artifacts" => value)
      expected = %w[false no off 0].include?(value.strip.downcase) ? 0 : 1
      expect(Dir["debug/*.tex"].size).to eq(expected)
      expect(Dir[".asciidoctor/latexmath/*/metadata.json"].size).to eq(expected)
    end
  end
end
