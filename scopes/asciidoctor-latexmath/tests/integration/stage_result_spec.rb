# frozen_string_literal: true

require "asciidoctor-latexmath"
require "json"
require "shellwords"

RSpec.describe "Stage result delivery" do
  table = JSON.parse(File.read(File.expand_path("../../verification/stages.json", __dir__)))
  table.each do |format, problem, stop, policy, keep, calls, outcome|
    it "carries #{format} #{problem} at step #{stop} under #{policy} with retention #{keep}" do
      within_tmpdir do |directory|
        Dir.chdir(directory) do
          runner = SpecSupport::FakeCommandRunner.new
          observed = []
          stub_tool_availability(dvisvgm: true, pdf2svg: true, pdftoppm: true, magick: true)
          elapsed = 0
          allow(Process).to receive(:clock_gettime).and_call_original
          allow(Process).to receive(:clock_gettime).with(Process::CLOCK_MONOTONIC) { 100.0 + elapsed }
          allow(runner).to receive(:run).and_wrap_original do |run, command, timeout:, **options|
            stage = {"pdflatex" => "compile", "dvisvgm" => "convert-svg", "pdftoppm" => "convert-png"}
            observed << [stage.fetch(File.basename(command.first)), timeout]
            result = run.call(command, timeout: timeout, **options)
            fault = (observed.size == stop) ? problem : "ok"
            elapsed += (fault == "timeout") ? timeout : 1
            if fault == "exit"
              result.stdout = "out<&>" + "x" * 600 + "out-end"
              result.stderr = "err<&>" + "y" * 600 + "err-end"
              result.exit_status = 7
            end
            result
          end
          args = {"latexmath-keep-artifacts" => (keep == 1) ? "true" : "false", "latexmath-artifacts-dir" => "retained"}
          source = "[latexmath, target=formula, format=#{format}, timeout=3, on-error=#{policy}]\n++++\nx^2\n++++\n\nStill processing."
          flow, reason, diagnostic, html = observe(runner, source, args)
          log = File.expand_path("retained/formula.log")
          cache = Dir[".asciidoctor/latexmath/*/{artifact,metadata.json}"]
          published = File.file?("formula.#{format}")
          expect(cache.size).to eq(published ? 2 : 0)
          expect(observed).to eq(calls)
          expect([reason, flow, File.file?(log) ? 1 : 0, published ? 1 : 0]).to eq(outcome)
          unless problem == "ok"
            expect(Dir["retained/*"].sort).to eq((keep == 1) ? %w[retained/formula.log retained/formula.tex] : [])
          end
          if problem == "exit"
            assert_fields(diagnostic, html, runner.commands.last, log, keep == 1)
          end
        end
      end
    end
  end

  def observe(runner, source, attributes)
    previous = Asciidoctor::LoggerManager.logger
    logger = Asciidoctor::MemoryLogger.new
    Asciidoctor::LoggerManager.logger = logger
    html = Asciidoctor::Latexmath::CommandRunner.with_backend(runner) do
      convert_with_extension(source, attributes: attributes)
    end
    expect(html).to include("Still processing.")
    errors = logger.messages.select { |row| row[:severity] == :ERROR }
    if html.include?('data-latex-error="1"')
      expect(errors.length).to eq(1)
      message = errors.first[:message]
      ["log", message.include?("timeout=1") ? "timeout" : "exit", message, html]
    else
      expect(errors).to be_empty
      expect(html).to include("<img")
      ["complete", "ok", "", html]
    end
  rescue Asciidoctor::Latexmath::RenderTimeoutError => error
    expect(error.message).to include("timeout=1", "remaining=0")
    ["abort", "timeout", error.message, nil]
  rescue Asciidoctor::Latexmath::StageFailureError => error
    ["abort", "exit", error.message, nil]
  ensure
    Asciidoctor::LoggerManager.logger = previous
  end

  def assert_fields(message, html, command, log, retained)
    expect(message).to include("exited with status 7", "hint:", Shellwords.join(command))
    expect(message).to include("svg-tool=dvisvgm") if File.basename(command.first) == "dvisvgm"
    if retained
      expect(message).to include(log)
      expect(File.read(log)).to include("exited with status 7")
    else
      expect(message).not_to include("formula.log")
      expect(message).to include("keep-artifacts")
    end
    return unless html

    fields = html.match(/<pre class="highlight latexmath-error" role="note" data-latex-error="1">\n(.*?)\n<\/pre>/m)[1].split("\n\n", 6)
    expect(fields.size).to eq(6)
    expect(fields[0]).to match(/\AError: .*exited with status 7.*\z/)
    expect(fields[1]).to eq("Command: #{Shellwords.join(command)}")
    expect(fields[2]).to eq("Stdout: out&lt;&amp;&gt;" + "x" * 600 + "out-end")
    expect(fields[3]).to eq("Stderr: err&lt;&amp;&gt;" + "y" * 600 + "err-end")
    expect(fields[4]).to eq("Source (AsciiDoc): x^2")
    expect(fields[5]).to start_with("Source (LaTeX): \\documentclass")
  end
end
