# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require_relative "../errors"

module Asciidoctor
  module Latexmath
    module Support
      class ConflictRegistry
        Entry = Struct.new(:signature, :details)

        def initialize
          @entries = {}
          @case_variants = {}
        end

        def available?(path, signature)
          entry = lookup(path)
          entry.nil? || entry.signature == signature
        end

        def check_claim!(path, signature, details, public_target: path)
          entry = lookup(path)
          return entry if entry.nil? || entry.signature == signature

          raise TargetConflictError, conflict_message(public_target, entry, normalize_details(details), signature)
        end

        def register!(path, signature, details, public_target: path)
          entry = check_claim!(path, signature, details, public_target: public_target)
          return entry if entry

          (case_variants[case_key(path)] ||= []) << path
          entries[path] = Entry.new(signature, normalize_details(details))
        end

        private

        attr_reader :entries, :case_variants

        def lookup(path)
          entry = entries[path]
          return entry if entry

          candidates = case_variants[case_key(path)]
          return unless candidates

          stat = File.lstat(path)
          matching_path = candidates.find { |candidate| same_directory_entry?(path, stat, candidate) }
          entries[matching_path]
        rescue Errno::ENOENT
          nil
        end

        def same_directory_entry?(path, stat, candidate)
          other_stat = File.lstat(candidate)
          return false unless stat.dev == other_stat.dev && stat.ino == other_stat.ino

          directory = File.dirname(path)
          other_directory = File.dirname(candidate)
          return false unless directory == other_directory || File.identical?(directory, other_directory)

          name = File.basename(path)
          other_name = File.basename(candidate)
          name == other_name || !separate_names?(directory, name, other_name)
        rescue Errno::ENOENT
          false
        end

        def separate_names?(directory, name, other_name)
          # Case-sensitive volumes can contain distinct hard links to the same inode.
          names = Dir.children(directory)
          return true if names.include?(name) && names.include?(other_name)

          normalized_name = normalize_filename(name)
          normalized_other = normalize_filename(other_name)
          return false if normalized_name == normalized_other

          normalized_names = names.map { |entry| normalize_filename(entry) }
          normalized_names.include?(normalized_name) && normalized_names.include?(normalized_other)
        rescue Errno::EACCES
          false
        end

        def case_key(path)
          return path.b.downcase unless path.valid_encoding?

          normalize_filename(path).downcase(:fold)
        end

        def normalize_filename(name)
          return name unless name.encoding == Encoding::UTF_8 && name.valid_encoding?

          name.unicode_normalize
        end

        def normalize_details(details)
          {
            location: details[:location] || "unknown location",
            format: (details[:format] || "unknown").to_s,
            content_hash: (details[:content_hash] || "").to_s,
            preamble_hash: (details[:preamble_hash] || "").to_s,
            fontsize_hash: (details[:fontsize_hash] || "").to_s,
            entry_type: (details[:entry_type] || "unknown").to_s
          }
        end

        def conflict_message(basename, existing_entry, incoming_details, incoming_signature)
          existing_details = existing_entry.details
          <<~MSG.strip
            conflicting target '#{basename}' already defined at #{existing_details[:location]} (signature #{signature_summary(existing_entry.signature, existing_details)}).
            new definition from #{incoming_details[:location]} would produce signature #{signature_summary(incoming_signature, incoming_details)}.
            hint: choose a unique target basename or remove the explicit target attribute.
          MSG
        end

        def signature_summary(signature, details)
          parts = []
          parts << "key=#{signature.to_s[0, 12]}" if signature
          parts << "format=#{details[:format]}"
          parts << "content=#{truncate(details[:content_hash])}"
          parts << "preamble=#{truncate(details[:preamble_hash])}"
          parts << "fontsize=#{truncate(details[:fontsize_hash])}"
          parts << "entry=#{details[:entry_type]}"
          parts.join(" ")
        end

        def truncate(value)
          text = value.to_s
          return "-" if text.empty?

          text[0, 12]
        end
      end
    end
  end
end
