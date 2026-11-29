// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#pragma warning disable CA1848 // Exercise the logging extension methods used by callers.

using System;
using System.Collections.Generic;
using Microsoft.Extensions.DependencyInjection;
using Xunit;
using Xunit.Abstractions;

namespace Microsoft.Extensions.Logging.Xunit.Tests
{
    public sealed class XunitLoggerTests
    {
        [Fact]
        public void LegacyConstructorsPreserveDefaultBehavior()
        {
            var output = new FakeTestOutputHelper();
            var logger = new XunitLogger(output, "LegacyCategory");

            Assert.True(logger.IsEnabled(LogLevel.Trace));
            Assert.True(logger.IsEnabled(LogLevel.Information));
            Assert.True(logger.IsEnabled(LogLevel.Critical));

            using (logger.BeginScope("IgnoredScope"))
            {
                logger.LogInformation("Hello legacy");
            }

            Assert.Single(output.Lines);
            var expected = $"info: LegacyCategory[0]{Environment.NewLine}      Hello legacy";
            Assert.Equal(expected, output.Lines[0]);
        }

        [Fact]
        public void IncludeScopesFalseByDefaultOmitsScopes()
        {
            var output = new FakeTestOutputHelper();
            using var provider = new XunitLoggerProvider(output, new XunitLoggerOptions());
            var logger = provider.CreateLogger("DefaultOptions");

            using (logger.BeginScope("OuterScope"))
            {
                logger.LogInformation("Message without scopes");
            }

            Assert.Single(output.Lines);
            Assert.DoesNotContain("OuterScope", output.Lines[0], StringComparison.Ordinal);
            var expected =
                $"info: DefaultOptions[0]{Environment.NewLine}      Message without scopes";
            Assert.Equal(expected, output.Lines[0]);
        }

        [Fact]
        public void IncludeScopesTrueFormatsNestedScopesAndRespectsDisposal()
        {
            var output = new FakeTestOutputHelper();
            using var provider = new XunitLoggerProvider(
                output,
                new XunitLoggerOptions { IncludeScopes = true });
            var logger = provider.CreateLogger("ScopedCategory");

            using (logger.BeginScope("Outer"))
            {
                using (logger.BeginScope("Inner"))
                {
                    logger.LogInformation("Inside nested");
                }

                logger.LogInformation("Inside outer");
            }

            logger.LogInformation("Outside scopes");

            Assert.Equal(3, output.Lines.Count);
            Assert.Equal(
                string.Join(
                    Environment.NewLine,
                    "info: ScopedCategory[0]",
                    "      => Outer => Inner",
                    "      Inside nested"),
                output.Lines[0]);
            Assert.Equal(
                string.Join(
                    Environment.NewLine,
                    "info: ScopedCategory[0]",
                    "      => Outer",
                    "      Inside outer"),
                output.Lines[1]);
            Assert.Equal(
                string.Join(
                    Environment.NewLine,
                    "info: ScopedCategory[0]",
                    "      Outside scopes"),
                output.Lines[2]);
        }

        [Fact]
        public void ExternalScopeProviderFlowsThroughLoggerFactory()
        {
            var output = new FakeTestOutputHelper();
            using var loggerFactory = LoggerFactory.Create(builder =>
            {
                builder.SetMinimumLevel(LogLevel.Trace);
                builder.AddXunit(output, options => options.IncludeScopes = true);
            });

            var loggerA = loggerFactory.CreateLogger("CategoryA");
            var loggerB = loggerFactory.CreateLogger("CategoryB");

            using (loggerA.BeginScope("SharedRequestId"))
            {
                loggerB.LogInformation("Cross-logger message");
            }

            Assert.Single(output.Lines);
            Assert.Contains("=> SharedRequestId", output.Lines[0], StringComparison.Ordinal);
            Assert.Contains("CategoryB[0]", output.Lines[0], StringComparison.Ordinal);
            Assert.Contains("Cross-logger message", output.Lines[0], StringComparison.Ordinal);
        }

        [Fact]
        public void SetScopeProviderUpdatesPreviouslyCreatedLoggers()
        {
            var output = new FakeTestOutputHelper();
            var externalScopeProvider = new LoggerExternalScopeProvider();
            using var provider = new XunitLoggerProvider(
                output,
                new XunitLoggerOptions { IncludeScopes = true });

            var logger = provider.CreateLogger("UpdatedCategory");
            provider.SetScopeProvider(externalScopeProvider);

            using (externalScopeProvider.Push("InjectedScope"))
            {
                logger.LogInformation("After SetScopeProvider");
            }

            Assert.Single(output.Lines);
            Assert.Contains("=> InjectedScope", output.Lines[0], StringComparison.Ordinal);
        }

        [Fact]
        public void MinLevelFiltersLowerLevelsAndSkipsFormatter()
        {
            var output = new FakeTestOutputHelper();
            var logger = new XunitLogger(
                output,
                "MinLevelCategory",
                new XunitLoggerOptions { MinLevel = LogLevel.Warning });

            Assert.False(logger.IsEnabled(LogLevel.Trace));
            Assert.False(logger.IsEnabled(LogLevel.Debug));
            Assert.False(logger.IsEnabled(LogLevel.Information));
            Assert.True(logger.IsEnabled(LogLevel.Warning));
            Assert.True(logger.IsEnabled(LogLevel.Error));
            Assert.True(logger.IsEnabled(LogLevel.Critical));
            Assert.False(logger.IsEnabled(LogLevel.None));

            var formatterCalled = false;
            logger.Log(
                LogLevel.Information,
                new EventId(1),
                "ignored",
                exception: null,
                (_, _) =>
                {
                    formatterCalled = true;
                    return "should not be formatted";
                });

            Assert.False(formatterCalled);
            Assert.Empty(output.Lines);

            logger.LogWarning("Visible warning");
            Assert.Single(output.Lines);
            Assert.Contains("warn: MinLevelCategory[0]", output.Lines[0], StringComparison.Ordinal);
        }

        [Fact]
        public void FilterPredicateControlsCategoryAndLevel()
        {
            var output = new FakeTestOutputHelper();
            using var provider = new XunitLoggerProvider(
                output,
                new XunitLoggerOptions
                {
                    MinLevel = LogLevel.Debug,
                    Filter = (category, level) =>
                        category.StartsWith("Allowed", StringComparison.Ordinal)
                        || level >= LogLevel.Error,
                });

            var allowedLogger = provider.CreateLogger("Allowed.Service");
            var blockedLogger = provider.CreateLogger("Blocked.Service");

            Assert.False(allowedLogger.IsEnabled(LogLevel.Trace));
            Assert.True(allowedLogger.IsEnabled(LogLevel.Debug));
            Assert.False(blockedLogger.IsEnabled(LogLevel.Warning));
            Assert.True(blockedLogger.IsEnabled(LogLevel.Error));

            blockedLogger.LogWarning("Suppressed warning");
            allowedLogger.LogDebug("Allowed debug");
            blockedLogger.LogError("Allowed error");

            Assert.Equal(2, output.Lines.Count);
            Assert.Contains("Allowed.Service", output.Lines[0], StringComparison.Ordinal);
            Assert.Contains("Blocked.Service", output.Lines[1], StringComparison.Ordinal);
        }

        [Fact]
        public void AddXunitRegistersProviderWithDependencyInjection()
        {
            var output = new FakeTestOutputHelper();
            var services = new ServiceCollection();
            services.AddLogging(builder =>
            {
                builder.SetMinimumLevel(LogLevel.Trace);
                builder.AddXunit(output, LogLevel.Warning);
            });

            using var serviceProvider = services.BuildServiceProvider();
            var logger = serviceProvider.GetRequiredService<ILogger<XunitLoggerTests>>();

            logger.LogInformation("Filtered out by AddXunit minLevel");
            logger.LogWarning("Captured via DI");

            Assert.Single(output.Lines);
            Assert.Contains("Captured via DI", output.Lines[0], StringComparison.Ordinal);
        }

        [Fact]
        public void AddXunitValidatesNullArguments()
        {
            var output = new FakeTestOutputHelper();
            ILoggingBuilder nullBuilder = null;

            Assert.Throws<ArgumentNullException>(() => nullBuilder.AddXunit(output));

            var services = new ServiceCollection();
            services.AddLogging(builder =>
            {
                Assert.Throws<ArgumentNullException>(() => builder.AddXunit(null));
                Assert.Throws<ArgumentNullException>(
                    () => builder.AddXunit(output, (Action<XunitLoggerOptions>)null));
                Assert.Throws<ArgumentNullException>(
                    () => builder.AddXunit(output, (XunitLoggerOptions)null));
            });
        }

        private sealed class FakeTestOutputHelper : ITestOutputHelper
        {
            public List<string> Lines { get; } = new List<string>();

            public void WriteLine(string message)
            {
                this.Lines.Add(message);
            }

            public void WriteLine(string format, params object[] args)
            {
                this.Lines.Add(
                    string.Format(System.Globalization.CultureInfo.InvariantCulture, format, args));
            }
        }
    }
}
