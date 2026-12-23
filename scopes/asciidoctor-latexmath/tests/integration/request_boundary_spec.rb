# frozen_string_literal: true

require "asciidoctor-latexmath"

RSpec.describe "Render request boundaries" do
  around do |example|
    within_tmpdir do |directory|
      Dir.chdir(directory) do
        @runner = SpecSupport::FakeCommandRunner.new
        Asciidoctor::Latexmath::CommandRunner.with_backend(@runner) { example.run }
      end
    end
  end

  it "applies supplied inline attributes without changing the document default" do
    stub_tool_availability
    document = Asciidoctor.load("", safe: :safe, attributes: {"latexmath-format" => "svg", "latexmath-ppi" => "300"})
    service = Asciidoctor::Latexmath::RendererService.new(document)
    attrs = {"format" => "png", "ppi" => "144", "keep-artifacts" => "true", "artifacts-dir" => "debug",
             "cachedir" => "cache", "alt" => "Coordinates"}
    result = service.render_inline_content(document, "f(x,y)", attrs)
    expect(result.target).to end_with(".png")
    expect(result.attributes.values_at("alt", "data-latex-original", "role")).to eq(["Coordinates", "f(x,y)", "math"])
    expect(@runner.commands.last).to include("-r", "144")
    expect(Dir["debug/*.pdf"].size).to eq(1)
    expect(Dir["cache/*/artifact"].size).to eq(1)
    expect(service.render_inline_content(document, "f(x,y)", {}).target).to end_with(".svg")
  end

  it "keeps ordinary commas and equal signs in quoted inline math" do
    html = convert_with_extension("A latexmath:[f(x,y)=x+y], then latexmath:[a,b=c].", attributes: {"latexmath-format" => "pdf"})
    expect(html).to include('data-latex-original="f(x,y)=x+y"', 'data-latex-original="a,b=c"')
  end

  it "serves five thousand warm inline references without launching any tool" do
    attrs = {"latexmath-format" => "pdf"}
    formula = "A latexmath:[x^2]."
    convert_with_extension(formula, attributes: attrs)
    expect(@runner.commands.length).to eq(1)
    @runner.commands.clear
    html = convert_with_extension(Array.new(5000, formula).join("\n\n"), attributes: attrs)
    expect(html.scan('data-latex-original="x^2"').size).to eq(5000)
    expect(@runner.commands).to be_empty
  end
end
