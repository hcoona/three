# frozen_string_literal: true

require "asciidoctor-latexmath"
require "json"

RSpec.describe "Process and document accounting" do
  large = "x" * 3001
  inputs = {"empty" => [], "failure" => ["\\error"], "single" => [large], "pair" => [large, large], "mixed" => [large, "\\error"]}.freeze

  cases = JSON.parse(File.read(File.expand_path("../../verification/logs.json", __dir__)))
  cases.each do |first, second, expected|
    it "accounts for #{first} followed by #{second}" do
      within_tmpdir do |dir|
        Dir.chdir(dir) do
          previous = Asciidoctor::LoggerManager.logger
          detector = Asciidoctor::Latexmath::Rendering::ToolDetector
          detector.reset!
          @runner = SpecSupport::FakeCommandRunner.new
          Asciidoctor::Latexmath::CommandRunner.with_backend(@runner) do
            expect([observe(inputs.fetch(first)), observe(inputs.fetch(second))]).to eq(expected)
          end
        ensure
          detector.reset!
          Asciidoctor::LoggerManager.logger = previous
        end
      end
    end
  end

  def observe(expressions)
    logger = CapturingLogger.new
    Asciidoctor::LoggerManager.logger = logger
    @runner.commands.clear
    blocks = expressions.map { |body| "[latexmath]\n++++\n#{body}\n++++" }
    probes = 0
    trace = TracePoint.new(:call) do |event|
      probes += 1 if event.method_id == :find_executable && event.self.is_a?(Asciidoctor::Latexmath::Rendering::ToolDetector)
    end
    html = trace.enable do
      convert_with_extension([*blocks, "End."].join("\n\n"), attributes: {"latexmath-format" => "pdf"})
    end
    expect(html).to include("End.")
    errors = html.scan('data-latex-error="1"').size
    images = html.scan("<img ").size
    renders = @runner.commands.size
    hits = images - renders
    expect(logger.messages.count { |level, _| level == :error }).to eq(errors)
    info = logger.messages.filter_map { |level, text| text if level == :info }
    stats = info.grep(/\Alatexmath stats:/)
    stats.each do |line|
      expect(line).to match(/\Alatexmath stats: renders=#{renders} cache_hits=#{hits} avg_render_ms=\d+ avg_hit_ms=\d+\z/)
    end
    tools = info.grep(/\Alatexmath\.tools:/).size
    expect(probes).to eq(tools * 9)
    timings = logger.messages.count { |level, text| level == :debug && text.start_with?("latexmath.timing:") }
    [renders, hits, errors, tools, timings, stats.length]
  end
end
