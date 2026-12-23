# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "shellwords"

require_relative "../command_runner"

module Asciidoctor
  module Latexmath
    module Rendering
      RendererResult = Struct.new(
        :output_path,
        :format,
        :intermediate,
        keyword_init: true # standard:disable Style/RedundantStructKeywordInit -- Preserve keyword-only initialization.
      )

      class Renderer
        def name
          raise NotImplementedError, "Renderer subclasses must implement #name"
        end

        def render(_request, _context)
          raise NotImplementedError, "Renderer subclasses must implement #render"
        end

        private

        def run_command(command, request, context, tool:, chdir:, env: {})
          budget = context.fetch(:timeout_budget) { CommandRunner::TimeoutBudget.new(request.timeout) }
          result = budget.within_remaining do |timeout|
            CommandRunner.run(command, timeout: timeout, chdir: chdir, env: env)
          end
          return result if result.exit_status == 0

          invocation = Shellwords.join(command)
          status = result.exit_status ? "exited with status #{result.exit_status}" : "terminated without an exit status"
          label = (name == "pdf_to_svg") ? " (svg-tool=#{tool})" : ""
          hint = if request.keep_artifacts && request.artifacts_dir && context[:log_artifact_path]
            "inspect #{File.join(request.artifacts_dir, File.basename(context[:log_artifact_path]))}"
          else
            "enable keep-artifacts and set artifacts-dir to retain the log"
          end
          message = <<~MSG.strip
            #{tool} #{status}#{label}
            command: #{invocation}
            stdout: #{truncate_output(result.stdout)}
            stderr: #{truncate_output(result.stderr)}
            hint: #{hint}
          MSG
          raise StageFailureError.new(message, command: invocation, stdout: result.stdout, stderr: result.stderr)
        end

        def truncate_output(output, limit = 500)
          return "" unless output

          return output if output.length <= limit

          "#{output[0, limit]}..."
        end
      end
    end
  end
end
