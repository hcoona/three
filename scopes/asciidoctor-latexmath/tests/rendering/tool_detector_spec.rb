# frozen_string_literal: true

# SPDX-FileCopyrightText: 2026 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "asciidoctor-latexmath"

RSpec.describe Asciidoctor::Latexmath::Rendering::ToolDetector do
  # Exercise cold lookups before emit_tool_summary can populate the shared cache.
  let(:request) { instance_double(Asciidoctor::Latexmath::RenderRequest, format: format, tool_overrides: {}) }
  let(:detector) { described_class.new(request, {}) }

  around do |example|
    original_path = ENV["PATH"]
    original_pathext = ENV["PATHEXT"]
    within_tmpdir do |directory|
      Dir.chdir(directory) do
        Dir.mkdir("bin")
        ENV["PATH"] = File.expand_path("bin")
        ENV["PATHEXT"] = ".EXE" if Gem.win_platform?
        described_class.reset!
        example.run
      end
    end
  ensure
    ENV["PATH"] = original_path
    ENV["PATHEXT"] = original_pathext
    described_class.reset!
  end

  shared_examples "an explicit converter" do |tool_name, selection_method|
    let(:request) do
      instance_double(Asciidoctor::Latexmath::RenderRequest,
        format: format, tool_overrides: {format => configured_tool})
    end

    context "when the override is an executable file" do
      let(:configured_tool) { install_converter(tool_name) }

      it "selects the configured executable" do
        selected = detector.public_send(selection_method)
        expect(selected.path).to eq(configured_tool)
        expect(selected.available).to be(true)
      end
    end

    context "when the override is a directory" do
      let(:configured_tool) { File.expand_path("converter-directory") }

      it "raises an actionable missing-tool error" do
        Dir.mkdir(configured_tool)

        expect { detector.public_send(selection_method) }.to raise_error(
          Asciidoctor::Latexmath::MissingToolError
        ) { |error| expect(error.message).to include("executable path", "hint:") }
      end
    end

    context "when the override is a nonexecutable file" do
      let(:configured_tool) { File.expand_path("converter.txt") }

      it "raises an actionable missing-tool error" do
        File.write(configured_tool, "not executable")
        File.chmod(0o644, configured_tool)

        expect { detector.public_send(selection_method) }.to raise_error(
          Asciidoctor::Latexmath::MissingToolError
        ) { |error| expect(error.message).to include("executable path", "hint:") }
      end
    end
  end

  context "with an explicit SVG override" do
    let(:format) { :svg }

    include_examples "an explicit converter", "pdf2svg", :ensure_svg_tool!
  end

  context "with an explicit PNG override" do
    let(:format) { :png }

    include_examples "an explicit converter", "pdftoppm", :ensure_png_tool!
  end

  context "with SVG output" do
    let(:format) { :svg }

    it "selects an installed SVG fallback on a cold lookup" do
      path = install_converter("pdf2svg")
      selected = detector.ensure_svg_tool!

      expect(selected.id).to eq(:pdf2svg)
      expect(selected.path).to eq(path)
    end

    it "reports missing SVG tools and an actionable remedy on a cold lookup" do
      expect { detector.ensure_svg_tool! }.to raise_error(Asciidoctor::Latexmath::MissingToolError) do |error|
        expect(error.tool).to eq(:dvisvgm)
        expect(error.message).to include("Tried: dvisvgm, pdf2svg", "install dvisvgm", "set :latexmath-format: pdf|png")
      end
    end
  end

  context "with PNG output" do
    let(:format) { :png }

    it "selects an installed PNG fallback on a cold lookup" do
      path = install_converter("gs")
      selected = detector.ensure_png_tool!

      expect(selected.id).to eq(:gs)
      expect(selected.path).to eq(path)
    end

    it "reports missing PNG tools and an actionable remedy on a cold lookup" do
      expect { detector.ensure_png_tool! }.to raise_error(Asciidoctor::Latexmath::MissingToolError) do |error|
        expect(error.tool).to eq(:pdftoppm)
        expect(error.message).to include("Tried: pdftoppm, magick, gs", "install pdftoppm", "set :latexmath-format: svg|pdf")
      end
    end
  end

  def install_converter(name)
    extension = Gem.win_platform? ? ".EXE" : ""
    path = File.join(ENV.fetch("PATH"), "#{name}#{extension}")
    File.write(path, "#!/bin/sh\nexit 97\n")
    File.chmod(0o755, path)
    path
  end
end
