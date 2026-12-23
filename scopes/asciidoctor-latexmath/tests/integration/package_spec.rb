# frozen_string_literal: true

require_relative "../support/gem_build"

RSpec.describe "Original Ruby package" do
  before(:context) do
    @directory = Dir.mktmpdir("latexmath-package-")
    @build = SpecSupport::GemBuild.new(@directory)
  end

  around do |example|
    @build.verify
    within_tmpdir do |directory|
      @tmp = directory.to_s
      example.run
    end
    @build.verify
  end

  after(:context) do
    @build&.verify
  ensure
    FileUtils.remove_entry_secure(@directory) if @directory && !ENV["CI_RSPEC_SESSION"]
  end

  it "reproduces the original gem at the committed epoch" do
    spec = Gem::Specification.load(File.join(SpecSupport::GemBuild::ROOT, SpecSupport::GemBuild::SPEC))
    expect(spec.name).to eq("asciidoctor-latexmath")
    expect(spec.version.to_s).to eq(@build.version)
    expect(spec.platform.to_s).to eq("ruby")
    rebuilt = @build.reproduce(@tmp)
    expect(FileUtils.compare_file(@build.path, rebuilt)).to be(true)
    @build.record("reproduction", {"digest" => Digest::SHA256.file(rebuilt).hexdigest})
  end

  it "matches the tracked payload and package contract" do
    package = Gem::Package.new(@build.path)
    package.verify
    spec = package.spec
    expect(spec.name).to eq("asciidoctor-latexmath")
    expect(spec.version.to_s).to eq(@build.version)
    expect(spec.platform.to_s).to eq("ruby")
    expect(spec.require_paths).to eq(["lib"])
    expect(spec.extensions).to be_empty
    expect(spec.licenses).to eq(["LGPL-3.0-or-later WITH LGPL-3.0-linking-exception"])
    expect(spec.required_ruby_version.to_s).to eq(">= 3.2")
    expect(spec.runtime_dependencies.map { |dep| [dep.name, dep.requirement.to_s] }).to eq([["asciidoctor", ">= 2.0, < 3.0"]])
    repo = "https://github.com/hcoona/three"
    project = "migration/template-default/scopes/asciidoctor-latexmath"
    expect(spec.homepage).to eq("#{repo}/blob/#{project}/README.md")
    expect(spec.metadata).to include(
      "github_repo" => repo,
      "homepage_uri" => spec.homepage,
      "documentation_uri" => spec.homepage,
      "source_code_uri" => "#{repo}/tree/#{project}",
      "changelog_uri" => "#{repo}/blob/#{project}/CHANGELOG.md",
      "bug_tracker_uri" => "#{repo}/issues"
    )
    files = @build.contents
    expect(files).to include("README.md", "LICENSE", "CHANGELOG.md", "lib/asciidoctor-latexmath.rb")
    expect(package.contents.sort).to eq(files)
    expect(spec.files.sort).to eq(files)
    package.extract_files(@tmp)
    hashes = files.to_h do |file|
      extracted = File.join(@tmp, file)
      expect(File.lstat(extracted)).to be_file
      expect(File.binread(extracted)).to eq(File.binread(File.join(SpecSupport::GemBuild::ROOT, file)))
      [file, Digest::SHA256.file(extracted).hexdigest]
    end
    # These package documents use simple inline links, anchors and HTTPS.
    %w[README.md CHANGELOG.md].each do |document|
      File.read(File.join(@tmp, document)).scan(/\]\(([^)\s]+)\)/).flatten.each do |target|
        next if target.start_with?("#", "https://")

        expect(files).to include(target.partition("#").first.delete_prefix("./")), "#{document}: missing packaged link #{target}"
      end
    end
    @build.record("contents", {"files" => hashes, "metadata" => spec.metadata})
  end

  it "renders block and inline SVGs from the installed original" do
    result = @build.consume(@tmp)
    expect(result.fetch("version")).to eq(@build.version)
    expect(result.fetch("images").values.uniq.length).to eq(2)
    expected = JSON.parse(File.read(File.expand_path("../../verification/recovery.json", __dir__)))
    expect(result.fetch("histories")).to eq(expected)
    @build.record("consumer", result)
  end
end
