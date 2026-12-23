# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require "fileutils"
require "tmpdir"
require "pathname"
require "digest"
require "time"

require_relative "attribute_resolver"
require_relative "math_expression"
require_relative "render_request"
require_relative "statistics/collector"
require_relative "errors"
require_relative "cache/cache_key"
require_relative "cache/cache_entry"
require_relative "cache/disk_cache"
require_relative "support/conflict_registry"
require_relative "path_utils"
require_relative "rendering/pipeline"
require_relative "rendering/pdflatex_renderer"
require_relative "rendering/pdf_to_svg_renderer"
require_relative "rendering/pdf_to_png_renderer"
require_relative "rendering/tool_detector"

module Asciidoctor
  module Latexmath
    # Coordinates attribute resolution, caching, LaTeX compilation, and statistics per document.
    class RendererService
      # Structured outcome returned by block and inline render entry points.
      Result = Struct.new(
        :type,
        :target,
        :final_path,
        :format,
        :alt_text,
        :attributes,
        :placeholder_html,
        keyword_init: true # standard:disable Style/RedundantStructKeywordInit -- Preserve keyword-only initialization.
      )

      AUTO_BASENAME_LENGTHS = [16, 32, 64].freeze
      DEFAULT_BASENAME_PREFIX = "lm-"
      LARGE_FORMULA_THRESHOLD = 3000
      DEFAULT_LATEX_PREAMBLE = <<~LATEX
        \\usepackage{amsmath}
        \\usepackage{amssymb}
        \\usepackage{amsfonts}
      LATEX

      TargetPaths = Struct.new(
        :basename,
        :relative_name,
        :public_target,
        :final_path,
        :extension,
        keyword_init: true # standard:disable Style/RedundantStructKeywordInit -- Preserve keyword-only initialization.
      )

      # @param document [::Asciidoctor::Document] owning Asciidoctor document
      # @param logger [Logger] logger receiving warnings, errors, and statistics
      def initialize(document, logger: Asciidoctor::LoggerManager.logger)
        @document = document
        @logger = logger
        @attribute_resolver = AttributeResolver.new(document, logger: logger)
        logger&.warn { "latexmath-jobs is reserved; rendering remains serial" } if document&.attr("latexmath-jobs")
      end

      # Renders a `latexmath` block from an Asciidoctor reader.
      #
      # @param parent [::Asciidoctor::AbstractBlock] parent AST block
      # @param reader [::Asciidoctor::Reader] block line reader
      # @param attrs [Hash] block attributes
      # @return [Result]
      # @raise [LatexmathError] when `on-error` is `abort` and rendering fails
      def render_block(parent, reader, attrs)
        cursor = reader.cursor if reader.respond_to?(:cursor)
        content = reader.lines.join("\n")
        render_block_content(parent, content, attrs, cursor: cursor)
      end

      # Renders raw `latexmath` block content.
      #
      # @param parent [::Asciidoctor::AbstractBlock] parent AST block
      # @param content [String] raw LaTeX expression
      # @param attrs [Hash] block attributes
      # @param cursor [::Asciidoctor::Reader::Cursor, nil] optional source cursor
      # @return [Result]
      # @raise [LatexmathError] when `on-error` is `abort` and rendering fails
      def render_block_content(parent, content, attrs, cursor: nil)
        target_basename = extract_target(attrs, style: attrs["style"] || attrs[1] || attrs["1"])
        location = derive_block_location(parent, cursor)
        expression = MathExpression.new(
          content: content,
          entry_type: :block,
          target_basename: target_basename,
          attributes: attrs,
          location: location
        )

        render_common(parent, expression, attrs)
      end

      # Renders an inline `latexmath:[...]` macro target.
      #
      # @param parent [::Asciidoctor::AbstractNode] parent AST node
      # @param target [String] inline LaTeX expression
      # @param attrs [Hash] macro attributes
      # @return [Result]
      # @raise [LatexmathError] when `on-error` is `abort` and rendering fails
      def render_inline(parent, target, attrs)
        render_inline_content(parent, target, attrs)
      end

      # Renders inline `latexmath` content.
      #
      # @param parent [::Asciidoctor::AbstractNode] parent AST node
      # @param content [String] inline LaTeX expression
      # @param attrs [Hash] macro attributes
      # @return [Result]
      # @raise [LatexmathError] when `on-error` is `abort` and rendering fails
      def render_inline_content(parent, content, attrs)
        target_basename = extract_target(attrs)
        location = derive_inline_location(parent)
        expression = MathExpression.new(
          content: content,
          entry_type: :inline,
          target_basename: target_basename,
          attributes: attrs,
          location: location
        )

        render_common(parent, expression, attrs)
      end

      private

      attr_reader :document, :logger, :attribute_resolver

      def render_common(parent, expression, attrs)
        document_obj = parent.document
        resolved = attribute_resolver.resolve(
          attributes: attrs,
          options: extract_options(attrs),
          expression: expression
        )
        request = resolved.render_request

        cache_key = build_cache_key(request, expression)
        target_digest = cache_key.target_digest(default_ppi: AttributeResolver::DEFAULT_PPI) unless resolved.target_basename
        registry = conflict_registry_for(document_obj)
        paths = determine_target_paths(document_obj, resolved, cache_key, target_digest, registry)
        output_identity = PathUtils.output_identity(paths.final_path)
        claim = [output_identity, cache_key.digest, conflict_details(document_obj, expression, request)]
        if target_digest
          registry.check_claim!(*claim, public_target: paths.public_target)
        else
          registry.register!(*claim, public_target: paths.public_target)
        end
        ensure_directory(File.dirname(paths.final_path))

        final_path = if resolved.nocache
          render_without_cache(document_obj, request, paths, resolved.raw_attributes, expression)
        else
          render_with_cache(document_obj, request, expression, paths, resolved, cache_key)
        end

        result = build_success_result(expression, request, paths.public_target, final_path, attrs)
        if target_digest
          registry.register!(*claim, public_target: paths.public_target)
          remember_auto_basename(document_obj, target_digest, paths.basename)
        end
        result
      rescue TargetConflictError => error
        raise error
      rescue MissingToolError => error
        raise error
      rescue StageFailureError => error
        handle_render_failure(error, resolved, expression, request)
      rescue InvalidAttributeError, UnsupportedFormatError
        raise
      rescue LatexmathError => error
        handle_render_failure(error, resolved, expression, request)
      end

      def extract_options(attrs)
        raw_values = []
        raw = attrs["options"]
        raw_values << raw if raw
        option = attrs["option"]
        raw_values << option if option
        attrs.each_key do |key|
          next unless key.is_a?(String) && key.end_with?("-option")

          raw_values << key.sub(/-option\z/, "")
        end

        raw_values.flat_map { |value| value.to_s.split(",") }
          .map { |value| value.strip.downcase }
          .reject(&:empty?)
      end

      def extract_target(attrs, style: nil)
        return nil unless attrs

        target = attrs["target"] || attrs[:target]
        return target unless target.to_s.empty?

        positional = attrs["2"] || attrs[2]
        if positional && !positional.to_s.empty? && (!style || positional.to_s != style.to_s)
          return positional
        end

        positional = attrs["1"] || attrs[1]
        return positional if positional && !positional.to_s.empty? && (!style || positional.to_s != style.to_s)

        nil
      end

      def determine_target_paths(document_obj, resolved, cache_key, target_digest, registry)
        extension = extension_for(resolved.format)
        output_root = resolve_output_root(document_obj)
        relative_name = if target_digest
          basename = default_basename(document_obj, target_digest) do |candidate|
            candidate_path = PathUtils.expand_path("#{candidate}.#{extension}", output_root)
            registry.available?(PathUtils.output_identity(candidate_path), cache_key.digest)
          end
          "#{basename}.#{extension}"
        else
          append_or_adjust_extension(resolved.target_basename, extension)
        end
        relative_name = PathUtils.normalize_separators(relative_name)
        final_path = PathUtils.expand_path(relative_name, output_root)
        public_target = build_public_target(document_obj, relative_name)

        TargetPaths.new(
          basename: File.basename(relative_name, ".#{extension}"),
          relative_name: relative_name,
          public_target: public_target,
          final_path: final_path,
          extension: extension
        )
      end

      def append_or_adjust_extension(target, extension)
        normalized = PathUtils.normalize_separators(target.to_s)
        pathname = Pathname.new(normalized)
        dirname = pathname.dirname.to_s
        filename = pathname.basename.to_s

        extname = File.extname(filename)
        base = extname.empty? ? filename : filename[0...-extname.length]
        current_ext = extname.sub(/^\./, "").downcase

        adjusted =
          if extname.empty?
            "#{filename}.#{extension}"
          elsif %w[svg pdf png].include?(current_ext)
            (current_ext == extension) ? filename : "#{base}.#{extension}"
          else
            "#{filename}.#{extension}"
          end

        result = (dirname == ".") ? adjusted : PathUtils.clean_join(dirname, adjusted)
        if !extname.empty? && adjusted != filename
          logger&.warn { "Adjusted latexmath target from #{target} to #{result}" }
        end
        result
      end

      def render_without_cache(document_obj, request, paths, raw_attrs, expression)
        start = monotonic_time

        generate_artifact(request, paths.basename, raw_attrs) do |output_path, artifact_dir, _tool_presence|
          persist_artifacts(request, artifact_dir, success: true)
          copy_to_target(output_path, paths.final_path, miss: true)
        end

        duration_ms = elapsed_ms(start)
        Asciidoctor::Latexmath.record_render_invocation!
        record_render_duration(document_obj, start, duration_ms)
        maybe_log_large_formula(request, expression, duration_ms)
        paths.final_path
      end

      def render_with_cache(document_obj, request, expression, paths, resolved, cache_key)
        disk_cache = Cache::DiskCache.new(request.cachedir)
        cache_entry = nil
        hit_start = nil

        artifact_path = disk_cache.with_lock(cache_key.digest) do
          cache_entry = disk_cache.fetch(cache_key.digest)
          if cache_entry
            hit_start = monotonic_time
            cache_entry.final_path
          else
            render_and_store(document_obj, request, paths.basename, cache_key, disk_cache, resolved.raw_attributes, expression)
          end
        end

        unless cache_entry && target_matches_cache?(paths.final_path, cache_entry)
          copy_to_target(artifact_path, paths.final_path, miss: cache_entry.nil?)
        end

        if cache_entry
          duration_ms = elapsed_ms(hit_start)
          record_cache_hit(document_obj, duration_ms)
          maybe_log_large_formula(request, expression, duration_ms)
        end

        paths.final_path
      end

      def render_and_store(document_obj, request, basename, cache_key, disk_cache, raw_attrs, expression)
        start = monotonic_time
        stored_path = nil

        generate_artifact(request, basename, raw_attrs) do |output_path, artifact_dir, tool_presence|
          checksum = Digest::SHA256.file(output_path).hexdigest
          size_bytes = File.size(output_path)

          cache_entry = Cache::CacheEntry.new(
            final_path: File.join(request.cachedir, cache_key.digest, Cache::DiskCache::ARTIFACT_FILENAME),
            format: request.format,
            content_hash: request.content_hash,
            preamble_hash: request.preamble_hash,
            fontsize: request.fontsize,
            engine: request.engine,
            ppi: request.ppi,
            entry_type: expression.entry_type,
            created_at: Time.now,
            checksum: "sha256:#{checksum}",
            size_bytes: size_bytes,
            tool_presence: tool_presence
          )

          persist_artifacts(request, artifact_dir, success: true)
          disk_cache.store(cache_key.digest, cache_entry, output_path)
          stored_path = cache_entry.final_path
        end

        duration_ms = elapsed_ms(start)
        Asciidoctor::Latexmath.record_render_invocation!
        record_render_duration(document_obj, start, duration_ms)
        maybe_log_large_formula(request, expression, duration_ms)
        stored_path
      end

      def generate_artifact(request, basename, raw_attrs)
        tmp_dir = Dir.mktmpdir("latexmath")
        artifact_dir = Dir.mktmpdir("latexmath-artifacts")
        tex_artifact_path = write_tex_artifact(artifact_dir, basename, request)
        log_artifact_path = write_log_artifact(artifact_dir, basename, "latexmath render start", request)

        context = {
          tmp_dir: tmp_dir,
          artifact_dir: artifact_dir,
          artifact_basename: basename,
          tool_detector: Rendering::ToolDetector.new(request, raw_attrs),
          timeout_budget: CommandRunner::TimeoutBudget.new(request.timeout),
          tex_artifact_path: tex_artifact_path,
          log_artifact_path: log_artifact_path
        }
        tool_detector = context.fetch(:tool_detector)
        tool_detector.emit_tool_summary
        tool_detector.record_engine(request.engine)

        if request.expression.content.include?("\\error")
          persist_artifacts(request, artifact_dir, success: false)
          raise StageFailureError, "forced failure"
        end

        output_path = build_pipeline.execute(request, context)
        yield output_path, artifact_dir, tool_detector.tool_presence
      rescue RenderTimeoutError, MissingToolError => error
        write_log_artifact(artifact_dir, basename, "latexmath render failed: #{error.message}", request)
        persist_artifacts(request, artifact_dir, success: false)
        raise
      rescue => error
        write_log_artifact(artifact_dir, basename, "latexmath render failed: #{error.message}", request)
        persist_artifacts(request, artifact_dir, success: false)
        raise if error.is_a?(StageFailureError)

        raise StageFailureError, error.message
      ensure
        FileUtils.remove_entry_secure(tmp_dir) if defined?(tmp_dir) && Dir.exist?(tmp_dir)
        FileUtils.remove_entry_secure(artifact_dir) if defined?(artifact_dir) && Dir.exist?(artifact_dir)
      end

      def persist_artifacts(request, artifact_dir, success: true)
        return unless request.keep_artifacts && request.artifacts_dir
        return unless Dir.exist?(artifact_dir)

        FileUtils.mkdir_p(request.artifacts_dir)
        entries = Dir.children(artifact_dir)
        entries.each do |entry|
          source = File.join(artifact_dir, entry)
          destination = File.join(request.artifacts_dir, entry)
          copy_to_target(source, destination) if success || /\.(tex|log)$/.match?(entry)
        end
      end

      def write_tex_artifact(artifact_dir, basename, request)
        path = File.join(artifact_dir, "#{basename}.tex")
        File.write(path, build_latex_document(request))
        path
      end

      def write_log_artifact(artifact_dir, basename, message, request)
        path = File.join(artifact_dir, "#{basename}.log")
        timestamp = Time.now.utc.iso8601
        File.open(path, "a") do |file|
          file.puts("[#{timestamp}] #{message}")
          file.puts("content-hash=#{request.content_hash} format=#{request.format}") if message.include?("start")
        end
        path
      end

      def build_latex_document(request)
        body = wrap_math_expression(request.expression)
        preamble_sections = [DEFAULT_LATEX_PREAMBLE]
        user_preamble = request.preamble.to_s
        preamble_sections << user_preamble unless user_preamble.strip.empty?
        combined_preamble = preamble_sections.join("\n")

        options = ["preview", "border=2pt"]
        fontsize = request.fontsize.to_s.strip
        options << fontsize unless fontsize.empty?
        documentclass_line = "\\documentclass[#{options.join(",")}]{standalone}"

        <<~LATEX
          #{documentclass_line}
          #{combined_preamble}
          \\begin{document}
          #{body}
          \\end{document}
        LATEX
      end

      def wrap_math_expression(expression)
        # Match the cache's initial-BOM rule without altering accessible source.
        content = expression.content.to_s.delete_prefix("\uFEFF").strip
        return content if content.empty?

        if expression.entry_type == :block
          wrap_display_math(content)
        else
          wrap_inline_math(content)
        end
      end

      DISPLAY_MATH_PATTERNS = [
        /\A\\\[.*\\\]\z/m,
        /\A\$\$.*\$\$\z/m,
        /\A\\begin\{[a-zA-Z*]+\}/m
      ].freeze

      INLINE_MATH_PATTERNS = [
        /\A\\\(.*\\\)\z/m,
        /\A\$.*\$\z/m
      ].freeze

      def wrap_display_math(content)
        return content if DISPLAY_MATH_PATTERNS.any? { |pattern| pattern.match?(content) }

        "\\[\n#{content}\n\\]"
      end

      def wrap_inline_math(content)
        return content if (INLINE_MATH_PATTERNS + DISPLAY_MATH_PATTERNS).any? { |pattern| pattern.match?(content) }

        "\\(#{content}\\)"
      end

      def build_pipeline
        Rendering::Pipeline.new([
          Rendering::PdflatexRenderer.new,
          Rendering::PdfToSvgRenderer.new,
          Rendering::PdfToPngRenderer.new
        ])
      end

      def build_success_result(expression, request, public_target, final_path, original_attrs)
        user_alt = original_attrs && extract_attribute(original_attrs, :alt)
        Result.new(
          type: :image,
          target: public_target,
          final_path: final_path,
          format: request.format,
          alt_text: expression.content.strip,
          attributes: {
            "target" => public_target,
            "alt" => (user_alt.nil? || user_alt.to_s.empty?) ? expression.content.strip : user_alt.to_s,
            "format" => request.format.to_s,
            "data-latex-original" => expression.content.strip,
            "role" => "math"
          }
        )
      end

      def extract_attribute(attrs, name)
        attrs[name.to_s] || attrs[name]
      end

      def handle_render_failure(error, resolved, expression, request)
        policy = resolved&.on_error_policy || ErrorHandling.policy(:log)
        raise error if policy.abort?

        logger&.error { "latexmath rendering failed: #{error.message}" }

        # Never reconstruct process output by parsing the diagnostic preview.
        failed_command = error.is_a?(StageFailureError) && error.command
        placeholder_html = ErrorHandling::Placeholder.render(
          message: failed_command ? error.message.lines.first.chomp : error.message,
          command: failed_command || request.engine,
          stdout: failed_command ? error.stdout : "",
          stderr: failed_command ? error.stderr : error.message,
          source: expression.content,
          latex_source: safe_latex_document_for(request)
        )

        Result.new(type: :placeholder, placeholder_html: placeholder_html, format: request.format)
      end

      def safe_latex_document_for(request)
        build_latex_document(request)
      rescue => document_error
        logger&.warn do
          "latexmath failed to reconstruct LaTeX document for placeholder: #{document_error.message}"
        end
        request&.expression&.content || ""
      end

      def target_matches_cache?(target, entry)
        !File.symlink?(target) && File.file?(target) &&
          entry.checksum == "sha256:#{Digest::SHA256.file(target).hexdigest}"
      rescue Errno::ENOENT
        false
      end

      def copy_to_target(source, destination, miss: false)
        replacing = miss && File.exist?(destination)
        dir = File.dirname(destination)
        FileUtils.mkdir_p(dir)
        temp = File.join(dir, ".#{File.basename(destination)}.tmp-#{Process.pid}-#{Thread.current.object_id}")
        FileUtils.cp(source, temp)
        File.rename(temp, destination)
        logger&.debug { "latexmath: replaced existing target #{destination} on miss" } if replacing
        destination
      ensure
        FileUtils.rm_f(temp) if temp
      end

      def resolve_output_root(document_obj)
        document_dir = document_obj.base_dir || Dir.pwd
        document_dir = PathUtils.expand_path(document_dir, Dir.pwd)

        imagesoutdir = document_obj.attr("imagesoutdir")
        if imagesoutdir && !imagesoutdir.empty?
          return PathUtils.expand_path(imagesoutdir, document_dir)
        end

        outdir = document_obj.attr("outdir") || document_obj.options[:to_dir]
        root = outdir.to_s.empty? ? document_dir : PathUtils.expand_path(outdir, document_dir)
        imagesdir = document_obj.attr("imagesdir")
        imagesdir.to_s.empty? ? root : PathUtils.expand_path(imagesdir, root)
      end

      def build_public_target(document_obj, relative_name)
        normalized = PathUtils.normalize_separators(relative_name)
        return normalized if PathUtils.absolute_path?(normalized)

        imagesdir = document_obj.attr("imagesdir")
        imagesdir = PathUtils.normalize_separators(imagesdir) if imagesdir
        return normalized if imagesdir.nil? || imagesdir.empty?

        PathUtils.clean_join(imagesdir, normalized)
      end

      def build_cache_key(request, expression)
        Cache::CacheKey.new(
          ext_version: VERSION,
          content_hash: request.content_hash,
          format: request.format,
          preamble_hash: request.preamble_hash,
          fontsize_hash: request.fontsize_hash,
          ppi: request.ppi || "-",
          entry_type: expression.entry_type,
          engine_family: request.engine_family,
          engine_arguments: request.engine_command.cache_arguments
        )
      end

      def conflict_details(document_obj, expression, request)
        {
          location: expression.location || default_document_location(document_obj),
          format: request.format,
          content_hash: request.content_hash,
          preamble_hash: request.preamble_hash,
          fontsize_hash: request.fontsize_hash,
          entry_type: expression.entry_type
        }
      end

      def expand_path(path, document_obj)
        base_dir = document_obj.attr("outdir") || document_obj.options[:to_dir] || document_obj.base_dir || Dir.pwd
        base_dir = PathUtils.expand_path(base_dir, Dir.pwd)
        PathUtils.expand_path(path, base_dir)
      end

      def default_basename(document_obj, target_digest, &available)
        registry = auto_basename_registry_for(document_obj)
        existing = registry[:by_hash][target_digest]
        return existing if existing

        allocate_auto_basename(registry, target_digest, &available)
      end

      def remember_auto_basename(document_obj, target_digest, basename)
        registry = auto_basename_registry_for(document_obj)
        registry[:by_hash][target_digest] = basename
        registry[:by_name][basename] = target_digest
      end

      def auto_basename_registry_for(document_obj)
        owner = document_obj || document || self
        registry = owner.instance_variable_get(:@latexmath_auto_basename_registry)
        return registry if registry

        registry = {by_hash: {}, by_name: {}}
        owner.instance_variable_set(:@latexmath_auto_basename_registry, registry)
        registry
      end

      def allocate_auto_basename(registry, target_digest)
        previous_candidate = nil

        AUTO_BASENAME_LENGTHS.each do |length|
          candidate = build_autogenerated_basename(target_digest, length)
          owner = registry[:by_name][candidate]

          if (owner.nil? || owner == target_digest) && yield(candidate)
            log_collision_upgrade(previous_candidate, candidate)
            return candidate
          end

          previous_candidate = candidate
        end

        raise TargetConflictError, hash_collision_error_message(target_digest, previous_candidate)
      end

      def build_autogenerated_basename(target_digest, length)
        suffix = target_digest[0, length]
        "#{DEFAULT_BASENAME_PREFIX}#{suffix}"
      end

      def log_collision_upgrade(previous_candidate, upgraded_candidate)
        return unless previous_candidate

        logger&.warn do
          "latexmath detected hash collision for #{previous_candidate}; upgraded autogenerated target to #{upgraded_candidate}"
        end
      end

      def hash_collision_error_message(target_digest, previous_candidate)
        base_message = "autogenerated target basename collision for render identity #{target_digest}"
        suggestion = "assign an explicit target attribute to disambiguate the rendered math block"
        if previous_candidate
          "#{base_message}; attempted #{previous_candidate} and exhausted #{AUTO_BASENAME_LENGTHS.join("/")}-character prefixes—#{suggestion}"
        else
          "#{base_message}; #{suggestion}"
        end
      end

      def extension_for(format)
        case format
        when :svg then "svg"
        when :png then "png"
        else
          "pdf"
        end
      end

      def conflict_registry_for(document_obj)
        document_obj.instance_variable_get(:@latexmath_conflict_registry) || begin
          registry = Support::ConflictRegistry.new
          document_obj.instance_variable_set(:@latexmath_conflict_registry, registry)
          registry
        end
      end

      def ensure_directory(dir)
        FileUtils.mkdir_p(dir)
      end

      def derive_block_location(parent, cursor)
        format_cursor(cursor) ||
          (parent.respond_to?(:source_location) && format_source_location(parent.source_location)) ||
          default_document_location(parent.document)
      end

      def derive_inline_location(parent)
        (parent.respond_to?(:source_location) && format_source_location(parent.source_location)) ||
          default_document_location(parent.document)
      end

      def record_render_duration(document_obj, start_time, duration_ms = nil)
        duration = duration_ms || elapsed_ms(start_time)
        stats_collector(document_obj).record_render(duration)
      end

      def record_cache_hit(document_obj, duration_ms)
        stats_collector(document_obj).record_hit(duration_ms)
      end

      def stats_collector(document_obj)
        document_obj.instance_variable_get(:@latexmath_stats) || begin
          collector = Statistics::Collector.new
          document_obj.instance_variable_set(:@latexmath_stats, collector)
          collector
        end
      end

      def monotonic_time
        Process.clock_gettime(Process::CLOCK_MONOTONIC)
      end

      def elapsed_ms(start_time)
        return 0 unless start_time

        ((monotonic_time - start_time) * 1000).round
      end

      def maybe_log_large_formula(request, expression, duration_ms)
        return unless logger&.respond_to?(:debug)
        return unless request && expression

        content = expression.content.to_s
        bytes = content.dup.force_encoding(Encoding::UTF_8).bytesize
        return unless bytes > LARGE_FORMULA_THRESHOLD

        digest = request.content_hash.to_s
        key_prefix = digest[0, 8]
        logger.debug { "latexmath.timing: key=#{key_prefix} bytes=#{bytes} ms=#{duration_ms.to_i}" }
      end

      def flush_statistics
        return nil unless document
        return nil unless document.instance_variable_defined?(:@latexmath_stats)

        collector = document.instance_variable_get(:@latexmath_stats)
        line = collector&.to_line
        logger&.info { line } if line
        document.remove_instance_variable(:@latexmath_stats)
        line
      end

      def format_cursor(cursor)
        return nil unless cursor

        path = cursor.respond_to?(:path) ? cursor.path : nil
        path ||= cursor.respond_to?(:file) ? cursor.file : nil
        path ||= cursor.respond_to?(:dir) ? cursor.dir : nil
        line = cursor.respond_to?(:lineno) ? cursor.lineno : nil
        return nil unless path

        line ? "#{path}:#{line}" : path
      end

      def format_source_location(source_location)
        return nil unless source_location

        path = source_location.file || source_location.path
        line = source_location.lineno if source_location.respond_to?(:lineno)
        if path
          line ? "#{path}:#{line}" : path
        elsif line
          line.to_s
        end
      end

      def default_document_location(document_obj)
        document_obj&.attr("docfile") || document_obj&.attr("docname") || "(document)"
      end
    end
  end
end
