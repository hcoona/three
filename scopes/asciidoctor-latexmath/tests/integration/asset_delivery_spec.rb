# frozen_string_literal: true

require "asciidoctor-latexmath"
require "json"

RSpec.describe "Image placement and retained files" do
  around do |example|
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        @runner = SpecSupport::FakeCommandRunner.new
        previous = Asciidoctor::LoggerManager.logger
        @logger = CapturingLogger.new
        Asciidoctor::LoggerManager.logger = @logger
        Asciidoctor::Latexmath::CommandRunner.with_backend(@runner) { example.run }
      ensure
        Asciidoctor::LoggerManager.logger = previous
      end
    end
  end

  cases = JSON.parse(File.read(File.expand_path("../../verification/assets.json", __dir__)))
  cases.each do |layout, format, keep, missing, expected|
    it "publishes #{format} under #{layout} with retention #{keep} and missing converter #{missing}" do
      stub_tool_availability(dvisvgm: missing.zero?, pdftoppm: missing.zero?)
      @html = (layout == "base") ? "doc.html" : "site/doc.html"
      @file = "widget.#{format}"
      @attrs = {"imagesdir" => "img", "latexmath-format" => format,
                "latexmath-keep-artifacts" => keep.to_s, "latexmath-artifacts-dir" => File.expand_path("debug")}
      @attrs["imagesoutdir"] = File.expand_path("other") if layout == "redirect"
      File.write("doc.adoc", "[latexmath,target=widget]\n++++\nx^2\n++++")
      @paths = {"base" => "img/#{@file}", "site" => "site/img/#{@file}", "other" => "other/#{@file}"}
      @paths.each_value { |path| FileUtils.mkdir_p(File.dirname(path)) }
      if keep == 1
        Dir.mkdir("debug")
        File.write("debug/widget.tex", "seed")
      end
      reader = File.open("debug/widget.tex") if keep == 1
      begin
        history = [render(layout, missing == 1, reader)]
        if missing.zero?
          FileUtils.rm_r("debug") if File.directory?("debug")
          history << render(layout, false, reader)
        end
        expect(history).to eq(expected)
      ensure
        reader&.close
      end
    end
  end

  def render(layout, missing, reader)
    @paths.each_value { |path| File.write(path, "stale") }
    before = @runner.commands.size
    action = lambda do
      Asciidoctor.convert_file("doc.adoc", to_dir: (layout == "base") ? "." : "site",
        safe: :safe, attributes: @attrs)
    end
    if missing
      expect(&action).to raise_error(Asciidoctor::Latexmath::MissingToolError)
      expect(File).not_to exist(@html)
      expect(Dir["{site,.}/.asciidoctor/latexmath/*/{metadata.json,artifact}"]).to be_empty
    else
      action.call
      expect(File.read(@html)).to include(%(src="img/#{@file}"))
    end
    changed = @paths.reject { |_, path| File.binread(path) == "stale" }
    expect(changed.size).to eq(missing ? 0 : 1)
    files = Dir["debug/*"].sort
    retained = if files.empty?
      "none"
    elsif missing
      expect(files).to eq(%w[debug/widget.log debug/widget.tex])
      expect(File.read("debug/widget.log")).to include("not available")
      "text"
    else
      expect(files).to eq(%W[debug/widget.log debug/widget.tex debug/widget.pdf debug/#{@file}].sort)
      expect(File.binread("debug/#{@file}")).to eq(File.binread(changed.values.fetch(0)))
      "all"
    end
    old = !reader || reader.pread(4, 0) == "seed"
    [@runner.commands.size - before, changed.keys.first || "stale", retained, old ? "old" : "new"]
  end

  it "warns once about reserved jobs without scheduling work" do
    convert_with_extension("A latexmath:[a] and latexmath:[b].", attributes: {"latexmath-jobs" => "2", "latexmath-format" => "pdf"})
    expect(@runner.commands.length).to eq(2)
    warnings = @logger.messages.select { |level, text| level == :warn && text.include?("latexmath-jobs") }
    expect(warnings.size).to eq(1)
  end

  it "reports replacement on a miss but not reuse or hit repair" do
    File.write("widget.pdf", "seed")
    source = "[latexmath,target=widget,format=pdf]\n++++\nx\n++++"
    2.times { convert_with_extension(source) }
    File.write("widget.pdf", "stale")
    convert_with_extension(source)
    expect(@runner.commands.size).to eq(1)
    messages = @logger.messages.select { |level, text| level == :debug && text.include?("widget.pdf") }
    expect(messages.size).to eq(1)
    expect(messages.first.last).to include("replaced")
  end
end
