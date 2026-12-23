# frozen_string_literal: true

require "asciidoctor-latexmath"

RSpec.describe "Render inputs and retained outputs" do
  around do |example|
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        @logger = Asciidoctor::MemoryLogger.new
        previous = Asciidoctor::LoggerManager.logger
        Asciidoctor::LoggerManager.logger = @logger
        @runner = SpecSupport::FakeCommandRunner.new
        Asciidoctor::Latexmath::CommandRunner.with_backend(@runner) { example.run }
      ensure
        Asciidoctor::LoggerManager.logger = previous
      end
    end
  end

  def block(header, attrs = {})
    stub_tool_availability
    convert_with_extension("[#{header}]\n++++\nx^2\n++++", attributes: {"imagesdir" => "images"}.merge(attrs))
  end

  it "uses the second positional format before the document default" do
    html = block("latexmath, widget, pdf", "latexmath-format" => "png")
    expect(html).to include('src="images/widget.pdf"')
    expect(File.binread("images/widget.pdf")).to start_with("%PDF")
    expect(@runner.commands.size).to eq(1)
  end

  it "keeps a named format ahead of the positional value" do
    expect(block("latexmath, widget, png, format=pdf")).to include('src="images/widget.pdf"')
  end

  ["latexmath, widget, gif", "latexmath, format=gif"].each do |header|
    it "rejects unsupported format before rendering #{header}" do
      expect { block(header) }.to raise_error(Asciidoctor::Latexmath::UnsupportedFormatError) { |error|
        expect(error.message).to include("gif", "pdf, png, svg", "hint:")
      }
      expect(@runner.commands).to be_empty
      expect(Dir.children(".")).to be_empty
    end
  end

  it "lists valid engines before execution" do
    expect { block("latexmath,engine=unknown") }.to raise_error(Asciidoctor::Latexmath::InvalidAttributeError) { |error|
      expect(error.message).to include("unknown", "lualatex, pdflatex, tectonic, xelatex", "hint:")
    }
    expect(@runner.commands).to be_empty
  end

  {"a.png" => "a.pdf", "b.eps" => "b.eps.pdf"}.each do |before, after|
    it "reports the final filename when adjusting #{before}" do
      expect(block("latexmath, target=#{before}, format=pdf")).to include(%(src="images/#{after}"))
      warnings = @logger.messages.select { |row| row[:severity] == :WARN }
      expect(warnings.one? { |row| row[:message].include?(before) && row[:message].include?(after) }).to be(true)
    end
  end

  it "keeps the default cache separate from the public image path" do
    block("latexmath, target=widget, format=pdf")
    expect(Dir[".asciidoctor/latexmath/*/metadata.json"].size).to eq(1)
    expect(Dir.children("images")).to eq(["widget.pdf"])
  end

  ["latexmath%nocache", "latexmath,cache=false", "latexmath"].each do |style|
    it "keeps the intermediate PDF for #{style}" do
      block("#{style}, target=formula, format=svg, options=keep-artifacts", "latexmath-cachedir" => "cache")
      kept = "cache/artifacts/formula"
      expect(File.binread("#{kept}.pdf")).to start_with("%PDF")
      expect(File.binread("#{kept}.svg")).to eq(File.binread("images/formula.svg"))
      expect(File).to exist("#{kept}.tex")
      expect(File).to exist("#{kept}.log")
      expect(Dir["cache/*/artifact"].size).to eq((style == "latexmath") ? 1 : 0)
    end
  end

  it "uses only the effective element preamble in the rendered source" do
    block("latexmath, target=formula, format=pdf, preamble=element, options=keep-artifacts",
      "latexmath-preamble" => "parent", "latexmath-artifacts-dir" => "kept")
    source = File.read("kept/formula.tex")
    expect(source).to include("element")
    expect(source).not_to include("parent")
    expect(File.binread("kept/formula.pdf")).to eq(File.binread("images/formula.pdf"))
  end

  it "does not add network policy flags for Tectonic" do
    block("latexmath, engine=tectonic, format=pdf", "latexmath-tectonic" => "tectonic --outdir old")
    expect(@runner.commands.length).to eq(1)
    expect(@runner.commands.first.take(2)).to eq(%w[tectonic --outdir])
    expect(@runner.commands.first.length).to eq(4)
    expect(@runner.commands.first.last).to end_with(".tex")
  end
end
