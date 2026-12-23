# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "digest"
require "asciidoctor-latexmath"

RSpec.describe Asciidoctor::Latexmath::Cache::CacheKey do
  let(:inputs) do
    {
      ext_version: "0.0.1",
      content_hash: "abc123",
      format: :svg,
      preamble_hash: "def456",
      fontsize_hash: "font789",
      ppi: "-",
      entry_type: :block,
      engine_family: :pdflatex,
      engine_arguments: ["pdflatex", "-synctex=1"]
    }
  end

  it "keeps render identity stable across gem versions while separating disk entries" do
    key = described_class.new(**inputs)
    upgraded = described_class.new(**inputs.merge(ext_version: "0.0.2"))

    expect(key.render_digest).to eq(upgraded.render_digest)
    expect(key.digest).not_to eq(upgraded.digest)
  end

  it "keeps distinct argument boundaries in the cache key" do
    multiline_argument = ["pdflatex", "--label=a\nb"]
    separate_arguments = ["pdflatex", "--label=a", "b"]
    first_key = described_class.new(**inputs.merge(engine_arguments: multiline_argument))
    second_key = described_class.new(**inputs.merge(engine_arguments: separate_arguments))

    expect(first_key.digest).not_to eq(second_key.digest)
  end

  it "changes digest when preamble hash changes" do
    key_a = described_class.new(**inputs)
    key_b = described_class.new(**inputs.merge(preamble_hash: "zzz"))

    expect(key_a.digest).not_to eq(key_b.digest)
  end

  it "changes the cache key when the engine family changes with unchanged arguments" do
    key = described_class.new(**inputs)
    different_family = described_class.new(**inputs.merge(engine_family: :xelatex))

    expect(key.digest).not_to eq(different_family.digest)
  end

  it "changes digest when fontsize hash changes" do
    key_a = described_class.new(**inputs)
    key_b = described_class.new(**inputs.merge(fontsize_hash: "other"))

    expect(key_a.digest).not_to eq(key_b.digest)
  end
end

RSpec.describe Asciidoctor::Latexmath::Cache::DiskCache do
  it "responds to fetch, store, and with_lock" do
    within_tmpdir do |dir|
      disk_cache = described_class.new(dir.join("cache"))

      expect(disk_cache).to respond_to(:fetch)
      expect(disk_cache).to respond_to(:store)
      expect(disk_cache).to respond_to(:with_lock)
    end
  end

  it "performs operations atomically via with_lock" do
    within_tmpdir do |dir|
      disk_cache = described_class.new(dir.join("cache"))

      expect { |blk| disk_cache.with_lock("digest", &blk) }
        .to yield_control
      expect(dir.join("cache/digest.lock")).to be_file
    end
  end
end
