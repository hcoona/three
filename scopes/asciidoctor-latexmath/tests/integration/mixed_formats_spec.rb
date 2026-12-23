# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "json"
require "fileutils"
require "asciidoctor-latexmath"

RSpec.describe "Mixed format rendering" do
  it "renders svg, png, and pdf outputs independently with separate cache entries" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        stub_tool_availability(dvisvgm: true, pdftoppm: true)
        Asciidoctor::Latexmath.reset_render_counters!

        source = <<~ADOC
          [latexmath]
          ++++
          x^2 + y^2 = z^2
          ++++

          [latexmath, format=png]
          ++++
          x^2 + y^2 = z^2
          ++++

          [latexmath, format=pdf]
          ++++
          x^2 + y^2 = z^2
          ++++
        ADOC

        convert_with_extension(source, attributes: {"imagesdir" => "images"})

        expect(Asciidoctor::Latexmath.render_invocations).to eq(3)

        svg_files = Dir.glob("images/*.svg")
        png_files = Dir.glob("images/*.png")
        pdf_files = Dir.glob("images/*.pdf")

        expect(svg_files.size).to eq(1)
        expect(png_files.size).to eq(1)
        expect(pdf_files.size).to eq(1)

        base_name = File.basename(svg_files.first, ".svg")
        expect(File.basename(png_files.first, ".png")).to eq(base_name)
        expect(File.basename(pdf_files.first, ".pdf")).to eq(base_name)

        cache_entries = Dir.glob(".asciidoctor/latexmath/*").select do |path|
          File.directory?(path) && File.exist?(File.join(path, "metadata.json"))
        end
        expect(cache_entries.size).to eq(3)

        formats = cache_entries.map do |path|
          metadata = JSON.parse(File.read(File.join(path, "metadata.json")))
          metadata.fetch("format")
        end
        expect(formats).to contain_exactly("svg", "png", "pdf")

        FileUtils.rm_rf("images")
        convert_with_extension(source, attributes: {"imagesdir" => "images"})

        expect(Asciidoctor::Latexmath.render_invocations).to eq(3)

        svg_files = Dir.glob("images/*.svg")
        png_files = Dir.glob("images/*.png")
        pdf_files = Dir.glob("images/*.pdf")

        expect(svg_files.size).to eq(1)
        expect(png_files.size).to eq(1)
        expect(pdf_files.size).to eq(1)
        expect(File.basename(svg_files.first, ".svg")).to eq(base_name)
        expect(File.basename(png_files.first, ".png")).to eq(base_name)
        expect(File.basename(pdf_files.first, ".pdf")).to eq(base_name)

        Asciidoctor::Latexmath.reset_render_counters!
      end
    end
  end

  it "rejects an occupied path when the automatic stem is already used in another format" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        stub_tool_availability(dvisvgm: true)
        attributes = {"imagesdir" => "images"}
        pdf = <<~ADOC
          [latexmath, format=pdf]
          ++++
          x^2
          ++++
        ADOC
        html = convert_with_extension(pdf, attributes: attributes)
        pdf_reference = html.match(/\bsrc="([^"]+\.pdf)"/)[1]
        stem = File.basename(pdf_reference, ".pdf")
        source = <<~ADOC
          #{pdf}

          [latexmath, target=#{stem}, format=svg]
          ++++
          y^2
          ++++

          [latexmath, format=svg]
          ++++
          x^2
          ++++
        ADOC

        runner = SpecSupport::FakeCommandRunner.new
        Asciidoctor::Latexmath::CommandRunner.with_backend(runner) do
          expect { convert_with_extension(source, attributes: attributes) }.to raise_error(
            Asciidoctor::Latexmath::TargetConflictError
          ) { |error| expect(error.message).to include("#{stem}.svg", "hint:") }
        end

        expect(runner.commands.map { |command| File.basename(command.first) }).to eq(%w[pdflatex dvisvgm])
        expect(File.binread(pdf_reference)).to eq("%PDF-FAKE #{stem}\n")
        expect(Dir.glob("images/*.svg")).to eq(["images/#{stem}.svg"])
      end
    end
  end

  it "does not reuse an automatic PNG target between distinct raster resolutions" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        stub_tool_availability(pdftoppm: true)
        source = <<~ADOC
          [latexmath, format=png]
          ++++
          x^2
          ++++

          [latexmath, format=png, ppi=200]
          ++++
          x^2
          ++++
        ADOC
        runner = SpecSupport::FakeCommandRunner.new

        html = Asciidoctor::Latexmath::CommandRunner.with_backend(runner) do
          convert_with_extension(source, attributes: {"imagesdir" => "images"})
        end

        references = html.scan(/\bsrc="([^"]+\.png)"/).flatten
        expect(references.uniq.size).to eq(2)
        expect(Dir.glob("images/*.png")).to match_array(references)
        conversions = runner.commands.select { |command| File.basename(command.first) == "pdftoppm" }
        expect(conversions.map { |command| command.fetch(command.index("-r") + 1) }).to eq(%w[300 200])
      end
    end
  end
end
