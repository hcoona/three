// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#pragma warning disable CA1848 // Exercise the logging extension methods used by callers.

using System;
using Xunit;
using IV3TestOutputHelper = Xunit.ITestOutputHelper;

namespace Microsoft.Extensions.Logging.Xunit.Tests
{
    public sealed class UnitTest1(IV3TestOutputHelper testOutputHelper) : IDisposable
    {
        private readonly LoggerFactory loggerFactory = new([
            new XunitLoggerProvider(new V2TestOutputHelperAdapter(testOutputHelper)),
        ]);

        [Fact]
        public void Test1()
        {
            var logger = this.loggerFactory.CreateLogger("Test1");
            logger.LogInformation("Hello World!");
            logger = this.loggerFactory.CreateLogger<UnitTest1>();
            logger.LogInformation("Hello World!");
        }

        public void Dispose()
        {
            this.loggerFactory.Dispose();
            GC.SuppressFinalize(this);
        }
    }
}
