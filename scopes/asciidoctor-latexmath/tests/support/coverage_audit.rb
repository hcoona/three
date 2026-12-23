# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

# The inherited FR/task audit, now native test support rather than a CLI.
module SpecSupport
  def self.coverage_audit(spec_text, tasks_text)
    fr_pattern = /FR-\d+/
    requirement_ids = spec_text.scan(fr_pattern).uniq.sort
    reference_ids = tasks_text.scan(fr_pattern).uniq.sort

    missing = requirement_ids - reference_ids
    unknown = reference_ids - requirement_ids

    requirement_to_tasks = Hash.new { |hash, key| hash[key] = [] }
    current_tasks = []

    tasks_text.each_line do |line|
      task_matches = line.scan(/T\d{3}/)
      current_tasks = task_matches.empty? ? [] : task_matches

      fr_refs = line.scan(fr_pattern)
      next if fr_refs.empty? || current_tasks.empty?

      fr_refs.each do |fr|
        requirement_to_tasks[fr].concat(current_tasks)
      end
    end

    requirement_to_tasks.each_value do |tasks|
      next if tasks.empty?

      unique = tasks.uniq
      tasks.replace(unique)
    end

    covered_count = requirement_ids.length - missing.length
    coverage = requirement_ids.empty? ? 1.0 : (covered_count.to_f / requirement_ids.length)

    {
      "status" => (missing.empty? && unknown.empty?) ? "ok" : "warning",
      "total_requirements" => requirement_ids.length,
      "covered_requirements" => covered_count,
      "coverage" => coverage.round(3),
      "missing_requirements" => missing,
      "unknown_references" => unknown,
      "requirement_to_tasks" => requirement_to_tasks.sort.to_h
    }
  end
end
