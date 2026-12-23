# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require_relative "errors"

module Asciidoctor
  module Latexmath
    class CommandRunner
      Result = Struct.new(
        :stdout,
        :stderr,
        :exit_status,
        :duration,
        keyword_init: true # standard:disable Style/RedundantStructKeywordInit -- Preserve keyword-only initialization.
      )

      class << self
        attr_writer :backend

        def backend
          @backend ||= SystemRunner.new
        end

        def run(command, timeout:, chdir:, env: {}, stdin: nil)
          backend.run(command, timeout: timeout, chdir: chdir, env: env, stdin: stdin)
        end

        def with_backend(temp_backend)
          previous = backend
          self.backend = temp_backend
          yield
        ensure
          self.backend = previous
        end
      end

      class NullRunner
        def run(_command, timeout:, **_rest)
          raise ArgumentError, "timeout must be positive" unless timeout&.positive?

          Result.new(stdout: "", stderr: "", exit_status: 0, duration: 0.0)
        end
      end

      class TimeoutBudget
        def initialize(timeout)
          @timeout = timeout
        end

        def within_remaining
          now = Process.clock_gettime(Process::CLOCK_MONOTONIC)
          @started_at ||= now
          @deadline ||= @started_at + @timeout

          result = yield remaining_at(now)
          remaining_at(Process.clock_gettime(Process::CLOCK_MONOTONIC))
          result
        rescue RenderTimeoutError => error
          elapsed = Process.clock_gettime(Process::CLOCK_MONOTONIC) - @started_at
          raise RenderTimeoutError, "#{error.message} (timeout=1 elapsed=#{elapsed.round(3)}s remaining=0)"
        end

        private

        def remaining_at(now)
          remaining = @deadline - now
          raise RenderTimeoutError, "execution timed out" unless remaining.positive?

          remaining
        end
      end

      class SystemRunner
        DEFAULT_WAIT_INTERVAL = 0.05
        KILL_GRACE_SECONDS = 2.0

        def run(command, timeout:, chdir:, env: {}, stdin: nil)
          raise ArgumentError, "timeout must be positive" unless timeout&.positive?

          start_time = Process.clock_gettime(Process::CLOCK_MONOTONIC)
          deadline = start_time + timeout
          stdout_read, stdout_write = IO.pipe
          stderr_read, stderr_write = IO.pipe

          spawn_options = {
            chdir: chdir,
            out: stdout_write,
            err: stderr_write
          }

          pid = Process.spawn(env, *command, spawn_options)
          stdout_write.close
          stderr_write.close

          stdout_thread = Thread.new { stdout_read.read }
          stderr_thread = Thread.new { stderr_read.read }

          status = wait_for_child(pid, deadline)
          raise RenderTimeoutError unless status

          stdout_output = read_output(stdout_thread, deadline)
          stderr_output = read_output(stderr_thread, deadline)
          duration = Process.clock_gettime(Process::CLOCK_MONOTONIC) - start_time

          Result.new(stdout: stdout_output, stderr: stderr_output, exit_status: status.exitstatus, duration: duration)
        rescue RenderTimeoutError
          terminate_child(pid) if pid && !status
          raise RenderTimeoutError, "command timed out after #{timeout}s"
        rescue Errno::ENOENT
          raise StageFailureError, "Working directory not found: #{chdir}" if chdir && !File.directory?(chdir)

          raise StageFailureError, "Executable not found: #{command.first}\nhint: install the tool or check its configured path"
        ensure
          stdout_thread&.kill
          stderr_thread&.kill
          [stdout_read, stdout_write, stderr_read, stderr_write].compact.each { |pipe| pipe.close unless pipe.closed? }
        end

        private

        def wait_for_child(pid, deadline)
          loop do
            result = Process.waitpid2(pid, Process::WNOHANG)
            return result.last if result

            remaining = deadline - Process.clock_gettime(Process::CLOCK_MONOTONIC)
            return nil unless remaining.positive?

            sleep([DEFAULT_WAIT_INTERVAL, remaining].min)
          end
        end

        def read_output(thread, deadline)
          raise RenderTimeoutError unless thread.join(remaining_time(deadline))

          thread.value
        end

        def remaining_time(deadline)
          remaining = deadline - Process.clock_gettime(Process::CLOCK_MONOTONIC)
          raise RenderTimeoutError unless remaining.positive?

          remaining
        end

        def terminate_child(pid)
          return if Process.wait(pid, Process::WNOHANG)

          unless Gem.win_platform?
            Process.kill("TERM", pid)
            grace_deadline = Process.clock_gettime(Process::CLOCK_MONOTONIC) + KILL_GRACE_SECONDS
            return if wait_for_child(pid, grace_deadline)
          end

          Process.kill("KILL", pid)
          Process.wait(pid)
        rescue Errno::ESRCH, Errno::ECHILD
        end
      end
    end
  end
end
