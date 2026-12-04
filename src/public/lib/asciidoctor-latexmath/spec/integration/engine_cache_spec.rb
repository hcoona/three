# frozen_string_literal: true

# SPDX-FileCopyrightText: 2026 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "asciidoctor-latexmath"
require "digest"
require "json"

class EngineCacheRunner < SpecSupport::FakeCommandRunner
  protected

  def simulate_command(command, chdir)
    tex_path = command.last
    executable = File.basename(command.first)
    option = command.find { |argument| argument.start_with?("-synctex=") }
    marker = File.read(tex_path)[/^% artifact-label (.+)$/, 1]
    identity = [executable, option, marker].compact.join(" ")
    basename = File.basename(tex_path, ".tex")

    File.binwrite(File.join(chdir, "#{basename}.pdf"), "%PDF-FAKE #{identity}\n")
  end
end

RSpec.describe "Configured engine cache" do
  let(:runner) { EngineCacheRunner.new }

  around do |example|
    within_tmpdir do |directory|
      Dir.chdir(directory) do
        Asciidoctor::Latexmath::CommandRunner.with_backend(runner) { example.run }
      end
    end
  end

  it "restores the requested engine artifact at a shared explicit target on warm hits" do
    pdf_source = pdf_block("pdflatex", target: "equation")
    xe_source = pdf_block("xelatex", target: "equation")
    output = "images/equation.pdf"

    expect(pdf_references(pdf_source)).to eq([output])
    expect(File.binread(output)).to eq("%PDF-FAKE pdflatex\n")

    expect(pdf_references(xe_source)).to eq([output])
    expect(File.binread(output)).to eq("%PDF-FAKE xelatex\n")
    expect(runner.commands.map(&:first)).to eq(%w[pdflatex xelatex])

    existing_timestamp = Time.utc(2001, 1, 1)
    File.utime(existing_timestamp, existing_timestamp, output)
    expect(pdf_references(xe_source)).to eq([output])
    expect(File.binread(output)).to eq("%PDF-FAKE xelatex\n")
    expect(File.mtime(output)).to eq(existing_timestamp)

    expect(pdf_references(pdf_source)).to eq([output])
    expect(File.binread(output)).to eq("%PDF-FAKE pdflatex\n")
    expect(runner.commands.map(&:first)).to eq(%w[pdflatex xelatex])
  end

  it "reuses the cache for equivalent configured command tokens" do
    source = pdf_block("xelatex", target: "equation")
    output = "images/equation.pdf"

    expect(pdf_references(source, attributes: {"latexmath-xelatex" => "xelatex -synctex=1"})).to eq([output])
    expect(pdf_references(source, attributes: {"latexmath-xelatex" => 'xelatex   "-synctex=1"'})).to eq([output])

    expect(File.binread(output)).to eq("%PDF-FAKE xelatex -synctex=1\n")
    expect(runner.commands.size).to eq(1)
    expect(runner.commands.fetch(0)).to include("-synctex=1")
  end

  it "creates a new entry when explicit arguments change within the same engine family" do
    source = pdf_block("xelatex", target: "equation")
    output = "images/equation.pdf"

    expect(pdf_references(source, attributes: {"latexmath-xelatex" => "xelatex -synctex=1"})).to eq([output])
    expect(File.binread(output)).to eq("%PDF-FAKE xelatex -synctex=1\n")

    expect(pdf_references(source, attributes: {"latexmath-xelatex" => "xelatex -synctex=0"})).to eq([output])
    expect(File.binread(output)).to eq("%PDF-FAKE xelatex -synctex=0\n")
    expect(runner.commands.map { |command| [command.first, command.grep(/\A-synctex=/)] })
      .to eq([["xelatex", ["-synctex=1"]], ["xelatex", ["-synctex=0"]]])
  end

  it "treats a valid pre-engine cache entry at the current gem version as cold" do
    legacy_artifact = seed_legacy_pdf("%PDF-FAKE legacy xelatex\n")
    output = "images/equation.pdf"

    expect(pdf_references(pdf_block("pdflatex", target: "equation"))).to eq([output])
    expect(File.binread(output)).to eq("%PDF-FAKE pdflatex\n")
    expect(runner.commands.map(&:first)).to eq(["pdflatex"])
    expect(File.binread(legacy_artifact)).to eq("%PDF-FAKE legacy xelatex\n")
  end

  it "keeps automatic targets distinct and stable for one formula with different render identities" do
    variants = [
      pdf_block("pdflatex"),
      pdf_block("xelatex"),
      pdf_block("pdflatex", preamble: "% artifact-label alternate")
    ]
    contents = ["%PDF-FAKE pdflatex\n", "%PDF-FAKE xelatex\n", "%PDF-FAKE pdflatex alternate\n"]

    first_refs = pdf_references(variants.join("\n"))
    expect(first_refs.uniq.size).to eq(3)
    expect(first_refs.map { |path| File.binread(path) }).to eq(contents)

    reversed_refs = pdf_references(variants.reverse.join("\n"))
    expect(reversed_refs).to eq(first_refs.reverse)
    expect(reversed_refs.map { |path| File.binread(path) }).to eq(contents.reverse)
    expect(runner.commands.map(&:first)).to eq(%w[pdflatex xelatex pdflatex])
  end

  it "extends an automatic name when a preceding explicit target owns the path" do
    automatic = pdf_block("pdflatex")
    short_reference = pdf_references(automatic).fetch(0)
    stem = File.basename(short_reference, ".pdf")
    explicit = pdf_block("xelatex", target: stem)

    references = pdf_references([explicit, automatic].join("\n"))

    expect(references).to match([short_reference, /\Aimages\/#{Regexp.escape(stem)}[0-9a-f]{16}\.pdf\z/])
    expect(references.map { |reference| File.binread(reference) }).to eq(
      ["%PDF-FAKE xelatex\n", "%PDF-FAKE pdflatex\n"]
    )
  end

  it "rejects an explicit path alias before it can overwrite an automatic target" do
    automatic = pdf_block("pdflatex")
    reference = pdf_references(automatic).fetch(0)
    stem = File.basename(reference, ".pdf")
    explicit = pdf_block("xelatex", target: "other/../#{stem}")

    expect { pdf_references([automatic, explicit].join("\n")) }.to raise_error(
      Asciidoctor::Latexmath::TargetConflictError
    ) { |error| expect(error.message).to include("#{stem}.pdf", "hint:") }
    expect(File.binread(reference)).to eq("%PDF-FAKE pdflatex\n")
    expect(runner.commands.map(&:first)).to eq(["pdflatex"])
  end

  it "rejects an explicit claim that aliases an automatic filename by case" do
    automatic = pdf_block("pdflatex")
    reference = pdf_references(automatic).fetch(0)
    upper_stem = File.basename(reference, ".pdf").upcase
    alias_path = File.join(File.dirname(reference), "#{upper_stem}.pdf")
    simulate_case_alias(alias_path, reference)
    explicit = pdf_block("xelatex", target: upper_stem)

    expect { pdf_references([automatic, explicit].join("\n")) }.to raise_error(
      Asciidoctor::Latexmath::TargetConflictError, /#{Regexp.escape(upper_stem)}\.pdf/
    )
    expect(File.binread(reference)).to eq("%PDF-FAKE pdflatex\n")
    expect(runner.commands.map(&:first)).to eq(["pdflatex"])
  end

  it "extends a new automatic stem for an earlier explicit case alias" do
    automatic = pdf_block("pdflatex")
    calibration = pdf_references(automatic, attributes: {"imagesdir" => "calibration", "latexmath-cache" => "false"})
    stem = File.basename(calibration.fetch(0), ".pdf")
    explicit = pdf_block("xelatex", target: stem.upcase)
    explicit_path = pdf_references(explicit).fetch(0)
    simulate_case_alias("images/#{stem}.pdf", explicit_path)

    references = pdf_references([explicit, automatic].join("\n"))

    expect(references).to match([explicit_path, /\Aimages\/#{Regexp.escape(stem)}[0-9a-f]{16}\.pdf\z/])
    expect(references.map { |reference| File.binread(reference) }).to eq(
      ["%PDF-FAKE xelatex\n", "%PDF-FAKE pdflatex\n"]
    )
  end

  it "uses directory entry identity for differently cased target filenames" do
    automatic = pdf_block("pdflatex")
    reference = pdf_references(automatic).fetch(0)
    upper_stem = File.basename(reference, ".pdf").upcase
    alternate = File.join(File.dirname(reference), "#{upper_stem}.pdf")
    explicit = pdf_block("xelatex", target: upper_stem)
    source = [automatic, explicit].join("\n")

    if File.exist?(alternate)
      expect { pdf_references(source) }.to raise_error(Asciidoctor::Latexmath::TargetConflictError)
      expect(File.binread(reference)).to eq("%PDF-FAKE pdflatex\n")
    else
      File.link(reference, alternate)

      expect(pdf_references(source)).to eq([reference, alternate])
      expect(File.binread(reference)).to eq("%PDF-FAKE pdflatex\n")
      expect(File.binread(alternate)).to eq("%PDF-FAKE xelatex\n")
    end
  end

  it "rejects an explicit claim through a symlink to an automatic output parent" do
    automatic = pdf_block("pdflatex")
    calibration = pdf_references(automatic, attributes: {"imagesdir" => "calibration", "latexmath-cache" => "false"})
    stem = File.basename(calibration.fetch(0), ".pdf")
    Dir.mkdir("images")
    File.symlink("images", "linked-images")
    explicit = pdf_block("xelatex", target: "../linked-images/#{stem}")

    expect { pdf_references([automatic, explicit].join("\n")) }.to raise_error(
      Asciidoctor::Latexmath::TargetConflictError
    ) { |error| expect(error.message).to include("linked-images/#{stem}.pdf", "hint:") }
    expect(File.binread("images/#{stem}.pdf")).to eq("%PDF-FAKE pdflatex\n")
    expect(runner.commands.map(&:first)).to eq(%w[pdflatex pdflatex])
  end

  it "rejects a conflicting target after creating a missing directory through a symlink" do
    automatic = pdf_block("pdflatex")
    calibration = pdf_references(automatic, attributes: {"imagesdir" => "calibration", "latexmath-cache" => "false"})
    stem = File.basename(calibration.fetch(0), ".pdf")
    Dir.mkdir("physical")
    File.symlink("physical", "linked")
    artifact_path = File.expand_path("physical/new/child/#{stem}.pdf")
    explicit = pdf_block("xelatex", target: artifact_path)

    expect(File).not_to exist("physical/new")
    expect {
      pdf_references([automatic, explicit].join("\n"), attributes: {"imagesoutdir" => "linked/new/child"})
    }.to raise_error(Asciidoctor::Latexmath::TargetConflictError) { |error|
      expect(error.message).to include("physical/new/child/#{stem}.pdf", "hint:")
    }
    expect(File.binread(artifact_path)).to eq("%PDF-FAKE pdflatex\n")
    expect(runner.commands.map(&:first)).to eq(%w[pdflatex pdflatex])
  end

  it "materializes a cache hit at a leaf symlink before its referent changes" do
    referent = pdf_block("pdflatex", target: "artifact")
    expect(pdf_references(referent)).to eq(["images/artifact.pdf"])
    File.symlink("artifact.pdf", "images/linked.pdf")
    cached = pdf_block("pdflatex", target: "linked")
    replacement = pdf_block("xelatex", target: "artifact")

    references = pdf_references([cached, replacement].join("\n"))

    expect(references).to eq(%w[images/linked.pdf images/artifact.pdf])
    expect(references.map { |reference| File.binread(reference) }).to eq(
      ["%PDF-FAKE pdflatex\n", "%PDF-FAKE xelatex\n"]
    )
    expect(File.symlink?(references.first)).to be(false)
    expect(runner.commands.map(&:first)).to eq(%w[pdflatex xelatex])
  end

  it "allows later claims after a failed automatic render produces only a placeholder" do
    automatic = pdf_block("pdflatex")
    calibration = pdf_references(automatic, attributes: {"imagesdir" => "calibration", "latexmath-cache" => "false"})
    stem = File.basename(calibration.fetch(0), ".pdf")
    explicit = pdf_block("xelatex", target: stem)
    fail_first = true
    allow(runner).to receive(:run).and_wrap_original do |run, command, **options|
      if File.basename(command.first) == "pdflatex" && fail_first
        fail_first = false
        raise Asciidoctor::Latexmath::StageFailureError, "fixture compiler failure"
      end

      run.call(command, **options)
    end

    html = convert_with_extension([automatic, explicit, automatic].join("\n"),
      attributes: {"imagesdir" => "images", "latexmath-on-error" => "log"})

    expect(html).to include("fixture compiler failure")
    ordered_outputs = html.scan(/(data-latex-error="1")|\bsrc="([^"]+\.pdf)"/).map do |placeholder, reference|
      placeholder || reference
    end
    expect(ordered_outputs).to match(
      ['data-latex-error="1"', "images/#{stem}.pdf", /\Aimages\/#{Regexp.escape(stem)}[0-9a-f]{16}\.pdf\z/]
    )
    expect(ordered_outputs.drop(1).map { |reference| File.binread(reference) }).to eq(
      ["%PDF-FAKE xelatex\n", "%PDF-FAKE pdflatex\n"]
    )
  end

  it "repairs an entry with invalid metadata and reuses the published replacement" do
    source = pdf_block("pdflatex")
    reference = pdf_references(source).fetch(0)
    metadata_path = Dir.glob(".asciidoctor/latexmath/*/metadata.json").fetch(0)
    metadata = JSON.parse(File.read(metadata_path))
    metadata.delete("created_at")
    File.write(metadata_path, JSON.generate(metadata))

    expect(pdf_references(source)).to eq([reference])
    expect(runner.commands.map(&:first)).to eq(%w[pdflatex pdflatex])
    repaired = JSON.parse(File.read(metadata_path))
    expect(repaired).to include(metadata)
    expect(Time.iso8601(repaired.fetch("created_at")).utc_offset).to eq(0)

    File.delete(reference)
    expect(pdf_references(source)).to eq([reference])
    expect(File.binread(reference)).to eq("%PDF-FAKE pdflatex\n")
    expect(runner.commands.map(&:first)).to eq(%w[pdflatex pdflatex])
  end

  def simulate_case_alias(alias_path, original_path)
    return if File.exist?(alias_path)

    actual_path = File.realpath(original_path)
    alias_path = File.join(File.dirname(actual_path), File.basename(alias_path))
    allow(File).to receive(:lstat).and_call_original
    allow(File).to receive(:lstat).with(alias_path).and_wrap_original do |lookup, _path|
      lookup.call(actual_path)
    end
  end

  def seed_legacy_pdf(bytes)
    content_hash = Digest::SHA256.hexdigest("x^2")
    preamble_hash = Digest::SHA256.hexdigest("")
    fontsize_hash = Digest::SHA256.hexdigest("12pt")
    old_fields = [Asciidoctor::Latexmath::VERSION, content_hash, "pdf", preamble_hash, fontsize_hash, "-", "block"]
    key = Digest::SHA256.hexdigest(old_fields.join("\n"))
    directory = File.join(".asciidoctor", "latexmath", key)
    FileUtils.mkdir_p(directory)
    metadata = {
      "version" => 1,
      "key" => key,
      "format" => "pdf",
      "content_hash" => content_hash,
      "preamble_hash" => preamble_hash,
      "fontsize" => "12pt",
      "engine" => "xelatex",
      "ppi" => nil,
      "entry_type" => "block",
      "created_at" => "2001-01-01T00:00:00Z",
      "checksum" => "sha256:#{Digest::SHA256.hexdigest(bytes)}",
      "size_bytes" => bytes.bytesize
    }
    File.write(File.join(directory, "metadata.json"), JSON.generate(metadata))
    artifact = File.join(directory, "artifact")
    File.binwrite(artifact, bytes)
    artifact
  end

  def pdf_block(engine, target: nil, preamble: nil)
    attributes = ["latexmath", "format=pdf", "engine=#{engine}"]
    attributes << "target=#{target}" if target
    attributes << %(preamble="#{preamble}") if preamble

    <<~ADOC
      [#{attributes.join(", ")}]
      ++++
      x^2
      ++++
    ADOC
  end

  def pdf_references(source, attributes: {})
    html = convert_with_extension(source, attributes: {"imagesdir" => "images"}.merge(attributes))
    html.scan(/\bsrc="([^"]+\.pdf)"/).flatten
  end
end
