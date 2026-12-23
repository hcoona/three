# frozen_string_literal: true

# Copy this consumer into a clean directory, with no Bundler or spec helper.
require "asciidoctor-latexmath"
require_relative "recovery"

spec = Gem.loaded_specs.fetch("asciidoctor-latexmath")
root = File.realpath(ENV.fetch("GEM_HOME")) + File::SEPARATOR
version, dependencies = ARGV
raise "Wrong installed gem" unless spec.name == "asciidoctor-latexmath" && spec.version.to_s == version && spec.platform.to_s == "ruby"
raise "Wrong API" unless version == Asciidoctor::Latexmath::VERSION && Asciidoctor::Latexmath.respond_to?(:register)
raise "Unexpected runner" unless Asciidoctor::Latexmath::CommandRunner.backend.instance_of?(Asciidoctor::Latexmath::CommandRunner::SystemRunner)
raise "Development bundle present" if Gem.loaded_specs.key?("rspec-core") || ENV["BUNDLE_GEMFILE"]
expected = JSON.parse(dependencies)
expected.each do |name, locked|
  dependency = Gem.loaded_specs.fetch(name)
  raise "Wrong dependency" unless dependency.version.to_s == locked && File.realpath(dependency.full_gem_path).start_with?(root)
end
raise "Unexpected dependency" unless spec.runtime_dependencies.all? { |dep| expected.key?(dep.name) }

File.write("consumer.adoc", <<~ADOC)
  [latexmath]
  ++++
  E = mc^2
  ++++

  Inline formula latexmath:[a^2 + b^2 = c^2].
ADOC
Asciidoctor.convert_file("consumer.adoc", safe: :safe, to_file: "consumer.html",
  attributes: {"latexmath-format" => "svg", "latexmath-on-error" => "abort"})
html = File.read("consumer.html")
block = html[/<div class="imageblock math"[^>]*>\s*<div class="content">\s*<img src="(lm-[0-9a-f]+\.svg)" alt="E = mc\^2"/, 1]
inline = html[/<span class="image math"><img src="(lm-[0-9a-f]+\.svg)" alt="a\^2 \+ b\^2 = c\^2"/, 1]
raise "Missing block or inline formula" unless block && inline && block != inline
raise "Unexpected placeholder" if html.include?("data-latex-error=")
images = [block, inline].to_h do |image|
  svg = File.read(image)
  raise "Invalid SVG" unless svg.match?(/<svg[\s>]/) && svg.include?("<path")
  [image, Digest::SHA256.file(image).hexdigest]
end
metadata = Dir[".asciidoctor/latexmath/*/metadata.json"]
raise "Wrong cache size" unless metadata.size == 2
cache = metadata.to_h do |file|
  meta = JSON.parse(File.read(file))
  digest = Digest::SHA256.file(File.join(File.dirname(file), "artifact")).hexdigest
  raise "Wrong cache entry" unless meta["key"] == File.basename(File.dirname(file)) && meta["checksum"] == "sha256:#{digest}"
  [meta.fetch("entry_type"), digest]
end
raise "Wrong cached output" unless cache == {"block" => images[block], "inline" => images[inline]}

# Resolve a real reader's relative image path, then force a warm repair.
File.write("nested.adoc", "[latexmath,target=equation]\n++++\nx^2\n++++")
FileUtils.mkdir_p("img")
File.write("img/equation.svg", "unrelated")
asset = "build/img/equation.svg"
Asciidoctor::Latexmath.reset_render_counters!
nested = 2.times.map do
  Asciidoctor.convert_file("nested.adoc", safe: :safe, to_dir: "build", mkdirs: true,
    attributes: {"imagesdir" => "img", "latexmath-on-error" => "abort"})
  page = "build/nested.html"
  src = File.read(page)[/<img src="([^"]+)"/, 1]
  raise "Unusable image reference" unless src && File.join(File.dirname(page), src) == asset && File.read(asset).include?("<path")
  raise "Wrote beside source" unless File.read("img/equation.svg") == "unrelated"
  digest = Digest::SHA256.file(asset).hexdigest
  File.unlink(asset)
  digest
end
raise "Incorrect warm repair" unless nested.uniq.size == 1 && Asciidoctor::Latexmath.render_invocations == 1

# Real child pipes, not a result manufactured by the suite's default runner.
Dir.mktmpdir do |dir|
  Dir.chdir(dir) do
    compiler = File.expand_path("test compiler.rb")
    File.write(compiler, <<~RUBY)
      STDOUT.write("out<&>" + "x" * 600 + "out-end")
      STDERR.write("err<&>" + "y" * 600 + "err-end")
      exit 7
    RUBY
    command = Shellwords.join([RbConfig.ruby, compiler])
    logger = Asciidoctor::MemoryLogger.new
    Asciidoctor::LoggerManager.logger = logger
    failure = Asciidoctor.convert("[latexmath,target=failure]\n++++\ny\n++++\n\nStill processing.",
      safe: :safe, attributes: {
        "latexmath-pdflatex" => command, "latexmath-format" => "pdf",
        "latexmath-keep-artifacts" => "true", "latexmath-artifacts-dir" => "retained"
      })
    output = "Stdout: out&lt;&amp;&gt;" + "x" * 600 + "out-end"
    error = "Stderr: err&lt;&amp;&gt;" + "y" * 600 + "err-end"
    raise "Lost child output" unless failure.include?("Command: #{command} ") && failure.include?("#{output}\n\n#{error}\n\nSource") && failure.include?("Still processing.")
    log = File.expand_path("retained/failure.log")
    messages = logger.messages.select { |row| row[:severity] == :ERROR }
    raise "Lost log path" unless messages.one? && messages.first[:message].include?(log) && File.read(log).include?("exited with status 7")
    raise "Published failure" unless Dir["**/*.pdf", ".asciidoctor/**/metadata.json", ".asciidoctor/**/artifact"].empty?
  end
end

inputs = JSON.parse(File.read("recovery.json")).map { |row| row.take(3) }
histories = Dir.mktmpdir do |work|
  Dir.chdir(work) { RecoveryProbe.new.histories(inputs) }
end
own = File.realpath(spec.full_gem_path) + File::SEPARATOR
raise "Foreign installation" unless own.start_with?(root)
loaded = $LOADED_FEATURES.select { |path| path.end_with?("/asciidoctor-latexmath.rb") || path.include?("/asciidoctor/latexmath/") }
raise "Wrong installed import origin" unless loaded.any? && loaded.all? { |p| File.realpath(p).start_with?(own) }
puts JSON.generate(version: version, dependencies: expected, root: root, installed: own,
  loaded: loaded.sort, images: images, cache: cache, histories: histories, nested: nested)
