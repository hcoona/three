# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "rbconfig"
require "spec_helper"
require "asciidoctor-latexmath"
require "asciidoctor/latexmath/command_runner"

RSpec.describe "Security and timeout handling" do
  before do
    @original_backend = Asciidoctor::Latexmath::CommandRunner.backend
  end

  after do
    Asciidoctor::Latexmath::CommandRunner.backend = @original_backend
  end

  it "strips shell-escape flags and enforces safe defaults" do
    capturing_runner = Class.new do
      attr_reader :commands

      def initialize
        @commands = []
      end

      def run(command, **_kwargs)
        @commands << command
        Asciidoctor::Latexmath::CommandRunner::Result.new(stdout: "", stderr: "", exit_status: 0, duration: 0.01)
      end
    end.new

    Asciidoctor::Latexmath::CommandRunner.backend = capturing_runner

    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          [latexmath, pdflatex="pdflatex -shell-escape -interaction=batchmode -output-directory=/tmp"]
          ++++
          x^2
          ++++
        ADOC

        convert_with_extension(source, attributes: {"imagesdir" => "images"})
      end
    end

    recorded = capturing_runner.commands.first
    expect(recorded).not_to include("-shell-escape")
    expect(recorded).to include("-no-shell-escape")
    expect(recorded).to include("-interaction=nonstopmode")
    expect(recorded).to include("-halt-on-error")

    output_dir_index = recorded.index("-output-directory")
    expect(output_dir_index).not_to be_nil
    expect(recorded[output_dir_index + 1]).to match(/latexmath/)
  end

  it "raises RenderTimeoutError when the command runner times out" do
    timeout_runner = Class.new do
      def run(_command, **_kwargs)
        raise Asciidoctor::Latexmath::RenderTimeoutError, "execution timed out"
      end
    end.new

    Asciidoctor::Latexmath::CommandRunner.backend = timeout_runner

    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          [latexmath, on-error=abort]
          ++++
          x^2
          ++++
        ADOC

        expect {
          convert_with_extension(source, attributes: {"imagesdir" => "images"})
        }.to raise_error(Asciidoctor::Latexmath::RenderTimeoutError)
      end
    end
  end

  it "renders placeholder when timeout occurs under on-error=log" do
    timeout_runner = Class.new do
      def run(_command, **_kwargs)
        raise Asciidoctor::Latexmath::RenderTimeoutError, "execution timed out"
      end
    end.new

    Asciidoctor::Latexmath::CommandRunner.backend = timeout_runner

    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          [latexmath, on-error=log]
          ++++
          x^2
          ++++
        ADOC

        html = convert_with_extension(source, attributes: {"imagesdir" => "images"})

        expect(html).to include("Error: execution timed out")
      end
    end
  end

  context "with an expression time budget" do
    let(:runner) { SpecSupport::FakeCommandRunner.new }
    let(:stage_seconds) { {"pdflatex" => 0.75, "dvisvgm" => 0.125} }
    let(:command_budgets) { [] }

    before do
      stub_tool_availability(dvisvgm: true)
      elapsed = 0.0
      allow(Process).to receive(:clock_gettime).and_call_original
      allow(Process).to receive(:clock_gettime).with(Process::CLOCK_MONOTONIC) { 100.0 + elapsed }
      allow(runner).to receive(:run).and_wrap_original do |run, command, timeout:, chdir:, **_options|
        tool = File.basename(command.first)
        command_budgets << [tool, timeout]
        duration = stage_seconds.fetch(tool)
        if duration > timeout
          elapsed += timeout
          raise Asciidoctor::Latexmath::RenderTimeoutError, "fixture stage timed out"
        end

        elapsed += duration
        run.call(command, timeout: timeout, chdir: chdir)
      end
      Asciidoctor::Latexmath::CommandRunner.backend = runner
    end

    it "passes only the remaining budget to conversion and renews the budget for the next expression" do
      within_tmpdir do |directory|
        Dir.chdir(directory) do
          source = [timed_formula("x^2"), timed_formula("y^2")].join("\n")
          html = convert_with_extension(source, attributes: {"imagesdir" => "images"})

          references = html.scan(/\bsrc="([^"]+\.svg)"/).flatten
          expect(references.size).to eq(2)
          expect(references.map { |reference| File.binread(reference) }).to eq(
            Array.new(2, "<svg><!-- fake dvisvgm output --></svg>")
          )
          expect(command_budgets).to eq([["pdflatex", 1.0], ["dvisvgm", 0.25]] * 2)
        end
      end
    end

    it "aborts when individually short stages exceed the shared budget" do
      stage_seconds["dvisvgm"] = 0.5

      within_tmpdir do |directory|
        Dir.chdir(directory) do
          expect {
            convert_with_extension(timed_formula("x^2"), attributes: {"imagesdir" => "images"})
          }.to raise_error(Asciidoctor::Latexmath::RenderTimeoutError)
          expect(command_budgets).to eq([["pdflatex", 1.0], ["dvisvgm", 0.25]])
          expect(Dir.glob("images/*.svg")).to be_empty
        end
      end
    end

    it "logs a timeout placeholder without starting the converter once the budget is exhausted" do
      stage_seconds["pdflatex"] = 1.0

      within_tmpdir do |directory|
        Dir.chdir(directory) do
          html = convert_with_extension(timed_formula("x^2", policy: "log"), attributes: {"imagesdir" => "images"})

          expect(html).to include('class="highlight latexmath-error"', "timeout=1", "remaining=0")
          expect(command_budgets).to eq([["pdflatex", 1.0]])
          expect(Dir.glob("images/*.svg")).to be_empty
        end
      end
    end

    def timed_formula(content, policy: "abort")
      <<~ADOC
        [latexmath, timeout=1, on-error=#{policy}]
        ++++
        #{content}
        ++++
      ADOC
    end
  end

  context "with the system command runner" do
    let(:system_runner) { Asciidoctor::Latexmath::CommandRunner::SystemRunner.new }

    it "times out after the launched child exits while its descendant still holds a pipe" do
      within_tmpdir do |directory|
        launcher = <<~RUBY
          spawn(*ARGV)
          sleep(0.01) until File.exist?("descendant.ready")
          File.write("launcher.exited", "ready")
        RUBY
        descendant = <<~RUBY
          File.write("descendant.ready", "ready")
          deadline = Process.clock_gettime(Process::CLOCK_MONOTONIC) + 3
          until File.exist?("descendant.release") || Process.clock_gettime(Process::CLOCK_MONOTONIC) >= deadline
            sleep(0.01)
          end
          File.write("descendant.finished", "finished")
        RUBY
        command = [RbConfig.ruby, "-e", launcher, RbConfig.ruby, "-e", descendant]

        begin
          expect { system_runner.run(command, timeout: 1, chdir: directory.to_s) }.to raise_error(
            Asciidoctor::Latexmath::RenderTimeoutError
          )
          expect(directory.join("launcher.exited").read).to eq("ready")
          expect(directory.join("descendant.finished")).not_to exist
        ensure
          directory.join("descendant.release").write("release")
          cleanup_deadline = Process.clock_gettime(Process::CLOCK_MONOTONIC) + 1
          while directory.join("descendant.ready").exist? && !directory.join("descendant.finished").exist?
            break if Process.clock_gettime(Process::CLOCK_MONOTONIC) >= cleanup_deadline

            sleep(0.01)
          end
        end
      end
    end

    it "signals only the current child PID when its command times out" do
      within_tmpdir do |directory|
        targets = []
        allow(Process).to receive(:kill).and_wrap_original do |kill, signal, *pids|
          targets.concat(pids)
          kill.call(signal, *pids)
        end
        command = [RbConfig.ruby, "-e", 'File.write("child.pid", Process.pid.to_s); sleep 3']

        expect { system_runner.run(command, timeout: 1, chdir: directory.to_s) }.to raise_error(
          Asciidoctor::Latexmath::RenderTimeoutError
        )
        expect(targets).to eq([Integer(directory.join("child.pid").read)])
      end
    end
  end
end
