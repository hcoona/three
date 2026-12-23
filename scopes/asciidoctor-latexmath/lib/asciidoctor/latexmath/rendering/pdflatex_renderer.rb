# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "fileutils"

require_relative "renderer"
require_relative "../errors"

module Asciidoctor
  module Latexmath
    module Rendering
      class PdflatexRenderer < Renderer
        def name
          "pdflatex"
        end

        def render(request, context)
          tmp_dir = context.fetch(:tmp_dir)
          FileUtils.mkdir_p(tmp_dir)

          tex_path = prepare_tex_source(context.fetch(:tex_artifact_path), tmp_dir, context.fetch(:artifact_basename))
          command = request.engine_command.for_render(tex_path, tmp_dir)

          run_command(command, request, context, tool: request.engine_family, chdir: tmp_dir, env: sanitized_env)

          pdf_path = pdf_path_for(context)
          unless File.exist?(pdf_path)
            raise StageFailureError, "pdflatex did not produce expected output: #{pdf_path}"
          end

          if request.keep_artifacts && request.artifacts_dir
            FileUtils.cp(pdf_path, context.fetch(:artifact_dir))
          end
          pdf_path
        rescue RenderTimeoutError, StageFailureError
          raise
        rescue => error
          raise StageFailureError, error.message
        end

        private

        def pdf_path_for(context)
          File.join(context.fetch(:tmp_dir), "#{context.fetch(:artifact_basename)}.pdf")
        end

        def prepare_tex_source(artifact_path, tmp_dir, basename)
          filename = "#{basename}.tex"
          destination = File.join(tmp_dir, filename)
          FileUtils.cp(artifact_path, destination)
          destination
        end

        def sanitized_env
          {
            "openout_any" => "p",
            "shell_escape" => "f"
          }
        end
      end
    end
  end
end
