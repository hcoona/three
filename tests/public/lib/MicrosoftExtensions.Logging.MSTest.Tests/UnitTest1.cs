// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#pragma warning disable CA1848 // Exercise the logging extension methods used by callers.

using System;
using Microsoft.VisualStudio.TestTools.UnitTesting;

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

        public void Dispose()
        {
            this.loggerFactory.Dispose();
            GC.SuppressFinalize(this);
        }
    }
}
