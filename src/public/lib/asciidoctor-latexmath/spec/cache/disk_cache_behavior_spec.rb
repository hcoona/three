# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "json"
require "tmpdir"
require "fileutils"
require "digest"
require "asciidoctor-latexmath"

RSpec.describe Asciidoctor::Latexmath::Cache::DiskCache do
  let(:cache_root) { Dir.mktmpdir("latexmath-cache-spec-") }
  let(:disk_cache) { described_class.new(cache_root) }
  let(:digest) { "abc123" }
  let(:source_path) { File.join(cache_root, "artifact.src") }
  let(:checksum) { Digest::SHA256.hexdigest("artifact-body") }
  let(:cache_entry) do
    Asciidoctor::Latexmath::Cache::CacheEntry.new(
      final_path: File.join(cache_root, "unused"),
      format: :svg,
      content_hash: "content-hash",
      preamble_hash: "preamble-hash",
      fontsize: "12pt",
      engine: "pdflatex",
      ppi: nil,
      entry_type: :block,
      created_at: Time.now,
      checksum: checksum,
      size_bytes: 13
    )
  end

  before do
    File.write(source_path, "artifact-body")
  end

  after do
    FileUtils.remove_entry(cache_root) if File.exist?(cache_root)
  end

  it "persists metadata with key and checksum" do
    disk_cache.store(digest, cache_entry, source_path)

    entry_root = File.join(cache_root, digest)
    metadata_path = File.join(entry_root, Asciidoctor::Latexmath::Cache::DiskCache::METADATA_FILENAME)
    artifact_path = File.join(entry_root, Asciidoctor::Latexmath::Cache::DiskCache::ARTIFACT_FILENAME)

    metadata = JSON.parse(File.read(metadata_path))

    expect(File).to exist(artifact_path)
    expect(metadata.fetch("key")).to eq(digest)
    expect(metadata.fetch("checksum")).to eq("sha256:#{checksum}")
    expect(metadata.fetch("format")).to eq("svg")
    expect(metadata.fetch("fontsize")).to eq("12pt")
  end

  it "treats checksum mismatch as cache miss" do
    disk_cache.store(digest, cache_entry, source_path)

    artifact_path = File.join(cache_root, digest, Asciidoctor::Latexmath::Cache::DiskCache::ARTIFACT_FILENAME)
    File.write(artifact_path, "tampered")

    expect(disk_cache.fetch(digest)).to be_nil
  end

  {
    "metadata that is not an object" => ->(_metadata) { [] },
    "metadata for a different key" => ->(metadata) { metadata.merge("key" => "other-key") },
    "an unsupported metadata version" => ->(metadata) { metadata.merge("version" => 2) },
    "a checksum with the wrong type" => ->(metadata) { metadata.merge("checksum" => 42) },
    "an unreadable creation time" => ->(metadata) { metadata.merge("created_at" => "invalid time") }
  }.each do |description, change_metadata|
    it "treats #{description} as a cache miss" do
      disk_cache.store(digest, cache_entry, source_path)
      metadata_path = File.join(cache_root, digest, described_class::METADATA_FILENAME)
      metadata = JSON.parse(File.read(metadata_path))
      File.write(metadata_path, JSON.generate(change_metadata.call(metadata)))

      expect(disk_cache.fetch(digest)).to be_nil
    end
  end

  context "with a matching artifact checksum" do
    let(:metadata_path) { File.join(cache_root, digest, described_class::METADATA_FILENAME) }

    before do
      disk_cache.store(digest, cache_entry, source_path)
    end

    it "treats absent tool presence in v1 metadata as a cache miss" do
      update_metadata { |metadata| metadata.delete("tool_presence") }

      expect(disk_cache.fetch(digest)).to be_nil
    end

    {
      "an absent PPI" => ->(metadata) { metadata.delete("ppi") },
      "a null PPI" => ->(metadata) { metadata["ppi"] = nil },
      "a PPI below the supported range" => ->(metadata) { metadata["ppi"] = 71 },
      "a PPI above the supported range" => ->(metadata) { metadata["ppi"] = 601 }
    }.each do |description, change_ppi|
      it "treats v1 PNG metadata with #{description} as a cache miss" do
        update_metadata do |metadata|
          metadata["format"] = "png"
          change_ppi.call(metadata)
        end

        expect(disk_cache.fetch(digest)).to be_nil
      end
    end

    {72 => "the minimum", 600 => "the maximum"}.each do |ppi, description|
      it "reuses a v1 PNG entry with #{description} supported PPI" do
        update_metadata do |metadata|
          metadata["format"] = "png"
          metadata["ppi"] = ppi
          metadata["tool_presence"] = {"pdftoppm" => true}
        end

        entry = disk_cache.fetch(digest)
        expect(entry).to have_attributes(format: :png, ppi: ppi, tool_presence: {"pdftoppm" => true})
        expect(File.binread(entry.final_path)).to eq("artifact-body")
      end
    end

    it "reuses a v1 SVG entry with null PPI and empty tool presence" do
      entry = disk_cache.fetch(digest)
      expect(entry).to have_attributes(format: :svg, ppi: nil, tool_presence: {})
      expect(File.binread(entry.final_path)).to eq("artifact-body")
    end

    def update_metadata
      metadata = JSON.parse(File.read(metadata_path))
      yield metadata
      File.write(metadata_path, JSON.generate(metadata))
    end
  end
end
