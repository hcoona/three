# frozen_string_literal: true

# Native RSpec support. A dry run emits passing JSON but runs no hooks.
require "json"

RSpec.configure do |config|
  attended = []
  config.append_after(:example) do |example|
    attended << example.id
  end

  config.after(:suite) do
    project = ENV.fetch("CI_RSPEC_PROJECT")
    gem = Gem::Specification.load(project) || raise("Cannot load the tested gemspec")
    # A globally installed runner must not stand in for the frozen bundle.
    tools = %w[rspec-core standard].map do |name|
      spec = Gem.loaded_specs.fetch(name)
      raise "Expected bundled #{name}" unless File.realpath(spec.full_gem_path).start_with?(File.realpath(ENV.fetch("GEM_HOME")) + File::SEPARATOR)
      spec.version.to_s
    end
    session = {
      invocation: ENV.fetch("CI_RSPEC_ID"),
      project: gem.loaded_from,
      name: gem.name,
      ruby: RUBY_VERSION,
      rspec: tools.first,
      standard: tools.last,
      bundler: Bundler::VERSION,
      gemfile: Bundler.default_gemfile.to_s,
      locked: Bundler::LockfileParser.bundled_with,
      frozen: Bundler.frozen_bundle?,
      unfiltered: config.inclusion_filter.empty? && config.exclusion_filter.empty?,
      cases: attended
    }
    File.open(ENV.fetch("CI_RSPEC_SESSION"), "wx") { |file| file.write(JSON.generate(session)) }
  end
end
