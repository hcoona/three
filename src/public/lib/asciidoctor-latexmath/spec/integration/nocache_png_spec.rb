# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "asciidoctor-latexmath"

RSpec.describe "%nocache png rendering" do
  it "renders png without storing cache entries" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          [latexmath%nocache, format=png, ppi=200]
          ++++
          x^2 + y^2 = z^2
          ++++
        ADOC

        convert_with_extension(source, attributes: {"imagesdir" => "images"})

        png = Dir.glob("images/*.png").fetch(0)
        expect(File.exist?(png)).to be(true)
        expect(Dir.exist?(".asciidoctor/latexmath")).to be(false)
      end
    end
  end

  it "rejects invalid ppi values" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          [latexmath%nocache, format=png, ppi=42]
          ++++
          x^2 + y^2 = z^2
          ++++
        ADOC

        expect {
          convert_with_extension(source, attributes: {"imagesdir" => "images"})
        }.to raise_error(Asciidoctor::Latexmath::InvalidAttributeError)
      end
    end
  end

  it "rejects non-integer ppi values" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          [latexmath%nocache, format=png, ppi=abc]
          ++++
          x^2 + y^2 = z^2
          ++++
        ADOC

        expect {
          convert_with_extension(source, attributes: {"imagesdir" => "images"})
        }.to raise_error(Asciidoctor::Latexmath::InvalidAttributeError)
      end
    end
  end

  it "raises when document-level ppi is out of range" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        source = <<~ADOC
          :latexmath-format: png
          :latexmath-ppi: 700

          [latexmath]
          ++++
          x^2 + y^2 = z^2
          ++++
        ADOC

        expect {
          convert_with_extension(source, attributes: {"imagesdir" => "images"})
        }.to raise_error(Asciidoctor::Latexmath::InvalidAttributeError)
      end
    end
  end

  it "ignores cache=true for both cache reads and writes under %nocache" do
    within_tmpdir do |dir|
      Dir.chdir(dir) do
        stub_tool_availability(pdftoppm: true)
        cached_source = <<~ADOC
          [latexmath, format=png, ppi=200]
          ++++
          x^2
          ++++
        ADOC
        uncached_source = cached_source.sub("[latexmath,", "[latexmath%nocache, cache=true,")
        attributes = {"imagesdir" => "images"}
        runner = SpecSupport::FakeCommandRunner.new

        Asciidoctor::Latexmath::CommandRunner.with_backend(runner) do
          convert_with_extension(uncached_source, attributes: attributes)
          expect(Dir.exist?(".asciidoctor/latexmath")).to be(false)

          convert_with_extension(cached_source, attributes: attributes)
          metadata = Dir.glob(".asciidoctor/latexmath/*/metadata.json").fetch(0)
          existing_timestamp = Time.utc(2001, 1, 1)
          File.utime(existing_timestamp, existing_timestamp, metadata)

          convert_with_extension(uncached_source, attributes: attributes)
          expect(File.mtime(metadata)).to eq(existing_timestamp)
          expect(Dir.glob(".asciidoctor/latexmath/*/metadata.json")).to eq([metadata])
        end

        expect(runner.commands.map { |command| File.basename(command.first) }).to eq(%w[pdflatex pdftoppm] * 3)
      end
    end
  end
end
