# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require_relative "rendering/engine_command"

module Asciidoctor
  module Latexmath
    class RenderRequest
      PPI_RANGE = 72..600

      attr_reader :expression, :format, :engine, :engine_family, :engine_command, :preamble, :fontsize, :ppi, :timeout, :keep_artifacts,
        :nocache, :cachedir, :artifacts_dir, :tool_overrides, :content_hash, :preamble_hash, :fontsize_hash

      def initialize(expression:, format:, engine:, preamble:, fontsize:, ppi:, timeout:, keep_artifacts:, nocache:, cachedir:, artifacts_dir:, tool_overrides:, content_hash:, preamble_hash:, fontsize_hash:, engine_family: :pdflatex)
        @expression = expression
        @format = format
        @engine = engine
        @engine_family = engine_family
        @engine_command = Rendering::EngineCommand.new(engine)
        @preamble = preamble
        @fontsize = fontsize
        @ppi = ppi
        @timeout = timeout
        @keep_artifacts = keep_artifacts
        @nocache = nocache
        @cachedir = cachedir
        @artifacts_dir = artifacts_dir
        @tool_overrides = tool_overrides
        @content_hash = content_hash
        @preamble_hash = preamble_hash
        @fontsize_hash = fontsize_hash
      end
    end
  end
end
