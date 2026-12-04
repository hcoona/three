# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "asciidoctor-latexmath"

RSpec.describe "Conflict detection" do
  it "raises when same basename is used for different formulas" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          [latexmath, foo]
          ++++
          x
          ++++

          [latexmath, foo]
          ++++
          y
          ++++
        ADOC

        expect {
          convert_with_extension(source, attributes: {"imagesdir" => "images"})
        }.to raise_error(Asciidoctor::Latexmath::TargetConflictError) { |error|
          expect(error.message).to include("conflicting target 'images/foo.svg'")
          expect(error.message).to include("hint:")
        }
      end
    end
  end

  it "raises before compiling a conflicting engine at a reused explicit target" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          [latexmath, target=equation, format=pdf, engine=pdflatex]
          ++++
          x^2
          ++++

          [latexmath, target=equation, format=pdf, engine=xelatex]
          ++++
          x^2
          ++++
        ADOC

        runner = SpecSupport::FakeCommandRunner.new
        Asciidoctor::Latexmath::CommandRunner.with_backend(runner) do
          expect {
            convert_with_extension(source, attributes: {"imagesdir" => "images"})
          }.to raise_error(Asciidoctor::Latexmath::TargetConflictError, /conflicting target 'images\/equation\.pdf'/)
        end

        expect(runner.commands.map(&:first)).to eq(["pdflatex"])
      end
    end
  end
end
