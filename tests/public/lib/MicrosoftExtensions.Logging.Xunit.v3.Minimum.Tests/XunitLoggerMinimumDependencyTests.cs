// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#pragma warning disable CA1848 // Exercise the logging extension methods used by callers.

using System;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Xunit.V3;
using Xunit;

namespace Microsoft.Extensions.Logging.Xunit.Tests
{
    public sealed class XunitLoggerMinimumDependencyTests(ITestOutputHelper output)
    {
        [Fact]
        public void NativeOutputSupportsScopesAndFiltersAtMinimumDependencies()
        {
            using var provider = new XunitLoggerProvider(
                output,
                new XunitLoggerOptions { IncludeScopes = true, MinLevel = LogLevel.Warning });
            var logger = provider.CreateLogger("MinimumDependencies");

            using (logger.BeginScope("Request scope"))
            {
                logger.LogInformation("Filtered message");
                logger.LogWarning("Visible warning");
            }

            var expected = string.Join(
                Environment.NewLine,
                "warn: MinimumDependencies[0]",
                "      => Request scope",
                "      Visible warning");
            Assert.Contains(expected, output.Output, StringComparison.Ordinal);
            Assert.DoesNotContain("Filtered message", output.Output, StringComparison.Ordinal);
        }

        [Fact]
        public void AddXunitRegistersNativeOutputAtMinimumDependencies()
        {
            var services = new ServiceCollection();
            services.AddLogging(builder => builder.AddXunit(output));
            using var provider = services.BuildServiceProvider();
            var factory = provider.GetRequiredService<ILoggerFactory>();

            factory.CreateLogger("MinimumRegistration").LogWarning("Registered output");

            Assert.Contains(
                "warn: MinimumRegistration[0]",
                output.Output,
                StringComparison.Ordinal);
            Assert.Contains("Registered output", output.Output, StringComparison.Ordinal);
        }
    }
}
