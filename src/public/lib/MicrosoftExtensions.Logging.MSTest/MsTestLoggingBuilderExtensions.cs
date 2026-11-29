// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Microsoft.Extensions.Logging.MSTest
{
    /// <summary>
    /// Extensions for directing logs to MSTest test output.
    /// </summary>
    public static class MsTestLoggingBuilderExtensions
    {
        /// <summary>
        /// Registers a logger provider for the supplied test context.
        /// </summary>
        /// <param name="builder">The logging builder to configure.</param>
        /// <param name="testContext">The test context that receives log messages.</param>
        /// <returns>The logging builder.</returns>
        public static ILoggingBuilder AddMSTest(
            this ILoggingBuilder builder, TestContext testContext)
        {
            return builder.AddProvider(new MsTestLoggerProvider(testContext));
        }
    }
}
