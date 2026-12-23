# frozen_string_literal: true

# SPDX-FileCopyrightText: 2025 Shuai Zhang
#
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

require_relative "../lib/asciidoctor/latexmath/version"
require "json"
require "open3"

module LatexmathGem
  def self.version(project_root)
    nbgv_path = ENV.fetch("THREE_WORKFLOW_RELEASE_NBGV_PATH", "").strip
    nbgv_command = nbgv_path.empty? ? ["dotnet", "tool", "run", "nbgv"] : [nbgv_path]
    stdout, stderr, status = Open3.capture3(
      *nbgv_command,
      "get-version",
      "--format",
      "json",
      chdir: project_root
    )

    unless status.success?
      message = stderr.strip
      raise "Failed to resolve asciidoctor-latexmath version with NBGV#{": #{message}" unless message.empty?}"
    end

    version = JSON.parse(stdout).fetch("SemVer2")
    Asciidoctor::Latexmath::Version.rubygems_version(version)
  end

  def self.configure(spec)
    spec.version = version(File.expand_path("..", __dir__))
    spec.authors = ["Shuai Zhang"]
    spec.email = ["zhangshuai.ustc@gmail.com"]

    spec.summary = "Offline latexmath rendering for Asciidoctor."
    spec.description = "Render latexmath blocks and inline macros to PDF/SVG/PNG assets using your local LaTeX toolchain."
    spec.homepage = "https://github.com/hcoona/three/blob/migration/template-default/scopes/asciidoctor-latexmath/README.md"
    spec.license = "LGPL-3.0-or-later WITH LGPL-3.0-linking-exception"

    spec.required_ruby_version = Gem::Requirement.new(">= 3.2")

    spec.metadata = {
      "homepage_uri" => spec.homepage,
      "source_code_uri" => "https://github.com/hcoona/three/tree/migration/template-default/scopes/asciidoctor-latexmath",
      "changelog_uri" => "https://github.com/hcoona/three/blob/migration/template-default/scopes/asciidoctor-latexmath/CHANGELOG.md",
      "github_repo" => "https://github.com/hcoona/three",
      "bug_tracker_uri" => "https://github.com/hcoona/three/issues",
      "documentation_uri" => "https://github.com/hcoona/three/blob/migration/template-default/scopes/asciidoctor-latexmath/README.md"
    }

    spec.files = Dir["lib/**/*", "README.md", "CHANGELOG.md", "LICENSE"]
    spec.require_paths = ["lib"]

    spec.add_runtime_dependency "asciidoctor", ">= 2.0", "< 3.0"

    spec.add_development_dependency "bundler", "~> 2.4"
    spec.add_development_dependency "rake", "~> 13.0"
    spec.add_development_dependency "rspec", "~> 3.13"
  end
end
