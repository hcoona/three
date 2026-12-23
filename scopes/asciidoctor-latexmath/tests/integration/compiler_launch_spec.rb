# frozen_string_literal: true

require "asciidoctor-latexmath"
require "shellwords"

RSpec.describe "Compiler launch diagnostics" do
  around do |example|
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        runner = Asciidoctor::Latexmath::CommandRunner
        runner.with_backend(runner::SystemRunner.new) { example.run }
      end
    end
  end

  it "identifies the missing executable without guessing from OS text" do
    missing = File.expand_path("Tool Kit/not present")
    attributes = {"latexmath-pdflatex" => Shellwords.join([missing, "-interaction=nonstopmode"]),
                  "latexmath-on-error" => "abort", "latexmath-format" => "pdf"}
    expect {
      convert_with_extension("[latexmath]\n++++\nx^2\n++++", attributes: attributes)
    }.to raise_error(Asciidoctor::Latexmath::StageFailureError) { |error|
      expect(error.message).to eq("Executable not found: #{missing}\nhint: install the tool or check its configured path")
    }
    expect(Dir["*.pdf", ".asciidoctor/**/artifact", ".asciidoctor/**/metadata.json"]).to be_empty
  end

  it "distinguishes a missing working directory from a missing program" do
    expect {
      Asciidoctor::Latexmath::CommandRunner.run([RbConfig.ruby, "--version"], timeout: 2, chdir: "gone")
    }.to raise_error(Asciidoctor::Latexmath::StageFailureError, /Working directory not found: gone/)
  end
end
