# frozen_string_literal: true

# SPDX-FileCopyrightText: 2026 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "shellwords"

require_relative "../errors"

module Asciidoctor
  module Latexmath
    module Rendering
      class EngineCommand
        DEFAULT_FLAGS = ["-interaction=nonstopmode", "-halt-on-error", "-file-line-error", "-no-shell-escape"].freeze
        DISALLOWED_FLAGS = %w[-shell-escape --shell-escape -enable-write18 --enable-write18].freeze

        def initialize(configured_command)
          @configured_command = configured_command
        end

        def cache_arguments
          ["argv", *normalized_arguments]
        rescue ArgumentError, StageFailureError
          # Leave command failures to the renderer so it can retain its diagnostics.
          ["unparsed", @configured_command.to_s]
        end

        def for_render(tex_path, output_directory)
          arguments = normalized_arguments
          output_flag = tectonic?(arguments.first) ? "--outdir" : "-output-directory"
          [*arguments, output_flag, output_directory, tex_path]
        end

        private

        def normalized_arguments
          @normalized_arguments ||= begin
            executable, *flags = Shellwords.shellsplit(@configured_command.to_s)
            raise StageFailureError, "pdflatex executable not specified" unless executable

            flags.reject! { |flag| DISALLOWED_FLAGS.include?(flag_name(flag)) }
            if %w[pdflatex xelatex lualatex].include?(executable_name(executable))
              DEFAULT_FLAGS.each do |required|
                flags.reject! { |flag| flag_name(flag) == flag_name(required) }
                flags << required
              end
            end

            configured_flags = if tectonic?(executable)
              without_output_directory(flags) { |flag| flag.start_with?("--outdir") }
            else
              without_output_directory(flags) { |flag| flag_name(flag) == "-output-directory" }
            end
            [executable, *configured_flags]
          end
        end

        def executable_name(executable)
          File.basename(executable).downcase.gsub(/[^a-z0-9]+/, "_")
        end

        def tectonic?(executable)
          executable_name(executable) == "tectonic"
        end

        def flag_name(flag)
          flag.split("=", 2).first
        end

        def without_output_directory(flags)
          result = []
          skip_value = false
          flags.each do |flag|
            if skip_value
              skip_value = false
            elsif yield(flag)
              skip_value = !flag.include?("=")
            else
              result << flag
            end
          end
          result
        end
      end
    end
  end
end
