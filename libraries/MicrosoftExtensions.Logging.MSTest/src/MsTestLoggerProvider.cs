// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Microsoft.Extensions.Logging.MSTest
{
    /// <summary>
    /// Provides logger instances for MSTest framework integration.
    /// </summary>
    /// <remarks>
    /// This provider creates logger instances that output log messages through the MSTest
    /// framework,
    /// making them visible in test results and output windows.
    /// </remarks>
    public sealed class MsTestLoggerProvider : ILoggerProvider
    {
#if !NETSTANDARD2_0 && !NET462
        private readonly TestContext? testContext;
#else
        private readonly TestContext testContext;
#endif

        /// <summary>
        /// Initializes a new instance of the <see cref="MsTestLoggerProvider"/> class
        /// that uses MSTest's ambient logger.
        /// </summary>
        public MsTestLoggerProvider()
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="MsTestLoggerProvider"/> class
        /// that writes to the supplied test context.
        /// </summary>
        /// <param name="testContext">The test context that receives log messages.</param>
        public MsTestLoggerProvider(TestContext testContext)
        {
            this.testContext = testContext ?? throw new ArgumentNullException(nameof(testContext));
        }

        /// <inheritdoc/>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="categoryName"/> is null.
        /// </exception>
        public ILogger CreateLogger(string categoryName)
        {
#if NET6_0_OR_GREATER
            ArgumentNullException.ThrowIfNull(categoryName);
#else
            if (categoryName is null)
            {
                throw new ArgumentNullException(nameof(categoryName));
            }
#endif

            return this.testContext is null
                ? new MsTestLogger(categoryName)
                : new MsTestLogger(categoryName, this.testContext);
        }

        /// <inheritdoc/>
        public void Dispose()
        {
            // No resources to dispose
        }
    }
}
