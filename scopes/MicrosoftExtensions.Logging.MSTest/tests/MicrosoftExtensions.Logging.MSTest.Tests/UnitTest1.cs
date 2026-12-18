// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#pragma warning disable CA1848 // Exercise the logging extension methods used by callers.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using System.Threading.Tasks;
using Microsoft.VisualStudio.TestTools.UnitTesting;
using Microsoft.VisualStudio.TestTools.UnitTesting.Logging;

namespace Microsoft.Extensions.Logging.MSTest.Tests
{
    [TestClass]
    public sealed class UnitTest1 : IDisposable
    {
        private readonly ILoggerFactory loggerFactory;

        public UnitTest1(TestContext testContext)
        {
            this.loggerFactory = LoggerFactory.Create(builder => builder
                .SetMinimumLevel(LogLevel.Trace)
                .AddMSTest(testContext));
        }

        [TestMethod]
        public void Test1()
        {
            var logger = this.loggerFactory.CreateLogger("Test1");
            logger.LogInformation("Hello World!");
            logger = this.loggerFactory.CreateLogger<UnitTest1>();
            logger.LogInformation("Hello World!");
        }

        [TestMethod]
        public void TestAllLogLevels()
        {
            var logger = this.loggerFactory.CreateLogger("TestAllLogLevels");

            logger.LogTrace("This is a trace message");
            logger.LogDebug("This is a debug message");
            logger.LogInformation("This is an information message");
            logger.LogWarning("This is a warning message");
            logger.LogError("This is an error message");
            logger.LogCritical("This is a critical message");
        }

        [TestMethod]
        public void TestLogWithException()
        {
            var logger = this.loggerFactory.CreateLogger("TestLogWithException");
            var exception = new InvalidOperationException("Test exception {with braces}");

            logger.LogError(exception, "An error occurred: {Message}", exception.Message);
        }

        [TestMethod]
        public void TestLogWithEventId()
        {
            var logger = this.loggerFactory.CreateLogger("TestLogWithEventId");
            var eventId = new EventId(42, "TestEvent");

            logger.Log(LogLevel.Information, eventId, "Test message with event ID");
        }

        [TestMethod]
        public void TestLoggerProviderCreateLogger()
        {
            using var provider = new MsTestLoggerProvider();
            var logger = provider.CreateLogger("TestCategory");

            Assert.IsNotNull(logger);
            Assert.IsInstanceOfType<MsTestLogger>(logger);
        }

        [TestMethod]
        public void TestLoggerProviderCreateLoggerWithNullName()
        {
            using var provider = new MsTestLoggerProvider();

            Assert.ThrowsExactly<ArgumentNullException>(() => provider.CreateLogger(null));
        }

        [TestMethod]
        public void TestMsTestLoggerConstructor()
        {
            var logger = new MsTestLogger("TestLogger");

            Assert.AreEqual("TestLogger", logger.Name);
        }

        [TestMethod]
        public void TestMsTestLoggerConstructorWithNullName()
        {
            Assert.ThrowsExactly<ArgumentNullException>(() => new MsTestLogger(null));
        }

        [TestMethod]
        public void TestIsEnabled()
        {
            var logger = new MsTestLogger("TestIsEnabled");

            // MSTest logger should always be enabled for all log levels
            Assert.IsTrue(logger.IsEnabled(LogLevel.Trace));
            Assert.IsTrue(logger.IsEnabled(LogLevel.Debug));
            Assert.IsTrue(logger.IsEnabled(LogLevel.Information));
            Assert.IsTrue(logger.IsEnabled(LogLevel.Warning));
            Assert.IsTrue(logger.IsEnabled(LogLevel.Error));
            Assert.IsTrue(logger.IsEnabled(LogLevel.Critical));
        }

        [TestMethod]
        public void TestBeginScope()
        {
            var logger = new MsTestLogger("TestBeginScope");

            using var scope = logger.BeginScope("Test scope");
            Assert.IsNotNull(scope);
        }

        [TestMethod]
        public void TestParallelLoggersWriteOnlyToTheirOwnContext()
        {
            var firstContext = new CapturingTestContext();
            var secondContext = new CapturingTestContext();
            using var firstFactory = LoggerFactory.Create(
                builder => builder.AddMSTest(firstContext));
            using var secondProvider = new MsTestLoggerProvider(secondContext);
            var firstLogger = firstFactory.CreateLogger("FirstContext");
            var secondLogger = secondProvider.CreateLogger("SecondContext");

            Parallel.Invoke(
                () => firstLogger.LogError(
                    new InvalidOperationException("First {exception}"), "First message"),
                () => secondLogger.LogInformation(new EventId(42), "Second message"));

            Assert.AreEqual(
                string.Join(Environment.NewLine, new[]
                {
                    "fail: FirstContext[0]",
                    "      First message",
                    "      System.InvalidOperationException: First {exception}",
                    string.Empty,
                }),
                firstContext.Output.ToString());
            Assert.AreEqual(
                "info: SecondContext[42]" + Environment.NewLine
                    + "      Second message" + Environment.NewLine,
                secondContext.Output.ToString());
        }

        [TestMethod]
        [DoNotParallelize]
        public void TestLegacyConstructorsWriteToAmbientLogger()
        {
            var messages = new List<string>();
            Logger.OnLogMessage += messages.Add;
            try
            {
                using var provider = new MsTestLoggerProvider();
                var logger = provider.CreateLogger("LegacyProvider");
                logger.LogError(
                    new InvalidOperationException("Provider {exception}"), "Provider message");

                var directLogger = new MsTestLogger("LegacyLogger");
                directLogger.LogError(
                    new InvalidOperationException("Logger {exception}"), "Logger message");
            }
            finally
            {
                Logger.OnLogMessage -= messages.Add;
            }

            var newline = Environment.NewLine;
            var expected = new[]
            {
                $"fail: LegacyProvider[0]{newline}      Provider message{newline}"
                    + "      System.InvalidOperationException: Provider {exception}",
                $"fail: LegacyLogger[0]{newline}      Logger message{newline}"
                    + "      System.InvalidOperationException: Logger {exception}",
            };
            Assert.AreSequenceEqual(expected, messages);
        }

        public void Dispose()
        {
            this.loggerFactory.Dispose();
            GC.SuppressFinalize(this);
        }

        private sealed class CapturingTestContext : TestContext
        {
            public StringBuilder Output { get; } = new StringBuilder();

            public override IDictionary<string, object> Properties { get; } =
                new Dictionary<string, object>();

            public override void Write(string message) => this.Output.Append(message);

            public override void Write(string format, params object[] args) =>
                this.Output.AppendFormat(CultureInfo.InvariantCulture, format, args);

            public override void WriteLine(string message) => this.Output.AppendLine(message);

            public override void WriteLine(string format, params object[] args) =>
                this.Output.AppendFormat(CultureInfo.InvariantCulture, format, args).AppendLine();

            public override void AddResultFile(string fileName) =>
                throw new NotSupportedException();

            public override void DisplayMessage(
                MessageLevel messageLevel, string message) =>
                throw new NotSupportedException();
        }
    }
}
