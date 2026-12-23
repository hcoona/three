# frozen_string_literal: true

require "digest"
require "json"
require "open3"
require "rbconfig"
require "rubygems/package"

module SpecSupport
  # Only the sealed build is shared; each example gets separate working state.
  class GemBuild
    ROOT = File.expand_path("../..", __dir__)
    NAME = "asciidoctor-latexmath"
    SPEC = "#{NAME}.gemspec"
    BIN = RbConfig::CONFIG.fetch("bindir")
    attr_reader :path, :version, :seal

    def initialize(directory)
      @directory = directory
      @epoch = run("git", "log", "-1", "--format=%ct").strip
      raise "Missing epoch" unless @epoch.match?(/\A\d+\z/)
      tool = ENV.fetch("THREE_WORKFLOW_RELEASE_NBGV_PATH", "").strip
      run("dotnet", "tool", "restore") if tool.empty?
      command = tool.empty? ? ["dotnet", "tool", "run", "nbgv"] : [tool]
      facts = JSON.parse(run(*command, "get-version", "--format", "json"))
      raise "Wrong version subject" unless facts.fetch("VersionFileFound") && facts.fetch("GitCommitId") == run("git", "rev-parse", "HEAD").strip
      @version = Gem::Version.new(facts.fetch("SemVer2").split("+").first).to_s
      @path = File.join(directory, "original.gem")
      run(Gem.ruby, File.join(BIN, "gem"), "build", "--norc", SPEC, "--output", path, env: {"SOURCE_DATE_EPOCH" => @epoch})
      File.chmod(0o400, path)
      # Retain the inode as well as measuring it, even across unlink.
      @original = File.open(path, "rb")
      @seal = measure.freeze
      record("build", {"commit" => facts.fetch("GitCommitId"), "epoch" => @epoch, "version" => version})
    end

    def verify
      raise "Original gem changed" unless File.identical?(@original, path) && measure == seal
    end

    def close
      @original.close
    end

    def record(name, body)
      verify
      File.open(File.join(@directory, "#{name}.json"), "wx") do |file|
        file.write(JSON.generate(body.merge("subject" => seal)))
      end
    end

    def reproduce(tmp)
      run(Gem.ruby, "-S", "rake", "release:verify[#{tmp}]", env: {"SOURCE_DATE_EPOCH" => @epoch})
      File.join(tmp, "#{NAME}-#{version}.gem")
    end

    def contents
      run("git", "ls-files", "-z", "--", "lib", "README.md", "CHANGELOG.md", "LICENSE").split("\0").sort
    end

    def consume(tmp)
      home = File.join(tmp, "gems")
      env = ENV.to_h.slice("PATH", "LANG", "LD_LIBRARY_PATH", "TMPDIR")
      env.update("GEM_HOME" => home, "GEM_PATH" => home, "HOME" => tmp)
      cache = File.join(tmp, "vendor", "cache")
      FileUtils.mkdir_p(cache)
      versions = %w[asciidoctor logger].to_h do |name|
        spec = Gem.loaded_specs.fetch(name)
        FileUtils.cp(spec.cache_file, cache)
        [name, spec.version.to_s]
      end
      %w[Gemfile Gemfile.lock].each { |name| FileUtils.cp(File.join(ROOT, name), tmp) }
      locked = env.merge("BUNDLE_GEMFILE" => File.join(tmp, "Gemfile"), "BUNDLE_FROZEN" => "1",
        "BUNDLE_WITHOUT" => "development", "BUNDLE_PATH__SYSTEM" => "true", "BUNDLE_DISABLE_VERSION_CHECK" => "true")
      run(Gem.ruby, File.join(BIN, "bundle"), "_#{Bundler::VERSION}_", "install", "--local", dir: tmp, env: locked, clean: true)
      verify
      run(Gem.ruby, File.join(BIN, "gem"), "install", "--norc", path, "--local", "--no-document", dir: tmp, env: env, clean: true)
      installed = File.join(home, "gems", "#{NAME}-#{version}")
      contents.each do |item|
        raise "Different installed #{item}" unless FileUtils.compare_file(File.join(ROOT, item), File.join(installed, item))
      end
      %w[fixtures/consumer.rb support/recovery.rb].each { |item| FileUtils.cp(File.join(__dir__, "..", item), tmp) }
      FileUtils.cp(File.join(ROOT, "verification/recovery.json"), tmp)
      output = run(Gem.ruby, "consumer.rb", version, JSON.generate(versions), dir: tmp, env: env, clean: true)
      JSON.parse(output)
    end

    private

    def run(*args, dir: ROOT, env: {}, clean: false)
      out, err, status = Open3.capture3(env, *args, chdir: dir, unsetenv_others: clean)
      raise "#{args.first} failed (#{status.exitstatus}): #{err.lines.first(3).join}" unless status.success?
      out
    end

    def measure
      stat = File.lstat(path)
      raise "Missing original gem" unless stat.file? && stat.nlink == 1 && stat.size.positive?
      {"path" => path, "length" => stat.size, "device" => stat.dev, "inode" => stat.ino,
       "sha256" => Digest::SHA256.file(path).hexdigest}
    end
  end
end
