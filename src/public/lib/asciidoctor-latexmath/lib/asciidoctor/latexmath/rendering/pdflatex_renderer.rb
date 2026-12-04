# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "fileutils"

require_relative "renderer"
require_relative "../command_runner"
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

          result = CommandRunner.run(command, timeout: request.timeout, chdir: tmp_dir, env: sanitized_env)
          unless result.exit_status.zero?
            message = <<~MSG.strip
              pdflatex exited with status #{result.exit_status}
              command: #{command.join(" ")}
              stdout: #{truncate_output(result.stdout)}
              stderr: #{truncate_output(result.stderr)}
            MSG
            raise StageFailureError, message
          end

          pdf_path = pdf_path_for(context)
          unless File.exist?(pdf_path)
            raise StageFailureError, "pdflatex did not produce expected output: #{pdf_path}"
          end

          pdf_path
        rescue RenderTimeoutError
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
