# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "digest"
require "json"

module Asciidoctor
  module Latexmath
    module Cache
      class CacheKey
        FORMAT_TAG = "latexmath-cache-v2"
        RENDER_FIELDS = %i[content_hash format preamble_hash fontsize_hash ppi entry_type engine_family engine_arguments].freeze
        TARGET_FIELDS = (RENDER_FIELDS - %i[format ppi]).freeze

        attr_reader :ext_version, *RENDER_FIELDS

        def initialize(ext_version:, content_hash:, format:, preamble_hash:, fontsize_hash:, ppi:, entry_type:, engine_family:, engine_arguments:)
          @ext_version = ext_version
          @content_hash = content_hash
          @format = format
          @preamble_hash = preamble_hash
          @fontsize_hash = fontsize_hash || "-"
          @ppi = ppi || "-"
          @entry_type = entry_type
          @engine_family = engine_family
          @engine_arguments = engine_arguments
        end

        def digest
          @digest ||= Digest::SHA256.hexdigest([FORMAT_TAG, ext_version, render_digest].join("\n"))
        end

        def render_digest
          @render_digest ||= Digest::SHA256.hexdigest(JSON.generate(values_for(RENDER_FIELDS)))
        end

        def target_digest(default_ppi:)
          # The extension already disambiguates formats, and default PPI shares their stem.
          target_ppi = (ppi == default_ppi) ? "-" : ppi
          Digest::SHA256.hexdigest(JSON.generate([*values_for(TARGET_FIELDS), target_ppi]))
        end

        private

        def values_for(fields)
          fields.map { |field| public_send(field) }
        end
      end
    end
  end
end
