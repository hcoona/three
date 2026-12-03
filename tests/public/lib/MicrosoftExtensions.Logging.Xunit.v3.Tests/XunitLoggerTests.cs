// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#pragma warning disable CA1848 // Exercise the logging extension methods used by callers.

using System;
using Microsoft.Extensions.Logging.Xunit.V3;
using Xunit;

namespace Microsoft.Extensions.Logging.Xunit.Tests
{
    public sealed class XunitLoggerTests(ITestOutputHelper output)
    {
        [Fact]
        public void ProviderWritesFormattedMessageToNativeOutput()
        {
            using var provider = new XunitLoggerProvider(output);
            var logger = provider.CreateLogger("NativeProvider");

            logger.LogInformation(new EventId(42), "Processed 3 items");

            var expected = $"info: NativeProvider[42]{Environment.NewLine}      Processed 3 items";
            Assert.Contains(expected, output.Output, StringComparison.Ordinal);
        }

        [Fact]
        public void AddXunitAppliesScopesAndFilteringToNativeOutput()
        {
            using var factory = LoggerFactory.Create(builder =>
            {
                builder.AddXunit(output, options =>
                {
                    options.IncludeScopes = true;
                    options.MinLevel = LogLevel.Warning;
                });
            });
            var logger = factory.CreateLogger("NativeRegistration");

            using (logger.BeginScope("Request scope"))
            {
                logger.LogInformation("Filtered message");
                logger.LogWarning("Visible warning");
            }

            var expected = string.Join(
                Environment.NewLine,
                "warn: NativeRegistration[0]",
                "      => Request scope",
                "      Visible warning");
            var actual = output.Output;
            Assert.Contains(expected, actual, StringComparison.Ordinal);
            Assert.DoesNotContain("Filtered message", actual, StringComparison.Ordinal);
        }
    }
}
