# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "digest"
require_relative "../support/coverage_audit"

RSpec.describe "Governance coverage audit" do
  it "reports requirement coverage consistent with spec and tasks" do
    docs = File.expand_path("../../docs", __dir__)
    spec = File.read(File.join(docs, "03-requirements", "rendering.md"))
    tasks = File.read(File.join(docs, "05-design", "task-references.md"))
    report = SpecSupport.coverage_audit(spec, tasks)
    ids = (1..51).map { |id| format("FR-%03d", id) }
    expect(spec.scan(/FR-\d+/).uniq.sort).to eq(ids)
    expect(tasks.scan(/FR-\d+/)).to eq(ids)
    expect(report.fetch("status")).to eq("ok")
    expect(report.fetch("total_requirements")).to eq(51)
    expect(report.fetch("covered_requirements")).to eq(51)
    expect(report.fetch("coverage")).to eq(1.0)
    expect(report.fetch("missing_requirements")).to be_empty
    expect(report.fetch("unknown_references")).to be_empty

    links = report.fetch("requirement_to_tasks")
    expect(ids - links.keys).to eq(%w[FR-033 FR-048])
    rows = links.map do |fr, references|
      expect(fr).to match(/\AFR-\d{3}\z/)
      expect(references).to all(match(/\AT\d{3}\z/))
      "#{fr}:#{references.join(",")}\n"
    end
    # Same-line associations in the original audit at 23ee22d9.
    expect(Digest::SHA256.hexdigest(rows.join)).to eq("b3ab5d85180b81174f17354838b213d60585df4eca6c016f33d76a62f68a2ffd")
  end
end
