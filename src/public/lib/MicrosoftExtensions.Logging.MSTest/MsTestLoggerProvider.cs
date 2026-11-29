// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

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

            return new MsTestLogger(categoryName);
        }

        /// <inheritdoc/>
        public void Dispose()
        {
            // No resources to dispose
        }
    }
}
