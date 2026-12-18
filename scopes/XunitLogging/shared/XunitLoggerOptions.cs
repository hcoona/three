// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

#if XUNIT_V3
namespace Microsoft.Extensions.Logging.Xunit.V3
#else
namespace Microsoft.Extensions.Logging.Xunit
#endif
{
    /// <summary>
    /// Options for configuring <see cref="XunitLogger"/> and <see cref="XunitLoggerProvider"/>.
    /// </summary>
    public class XunitLoggerOptions
    {
        /// <summary>
        /// Gets or sets a value indicating whether scopes should be included in log output.
        /// Defaults to <see langword="false"/> to preserve backward-compatible output formatting.
        /// </summary>
        public bool IncludeScopes { get; set; }

        /// <summary>
        /// Gets or sets the minimum <see cref="LogLevel"/> to be logged.
        /// Defaults to <see cref="LogLevel.Trace"/>.
        /// </summary>
        public LogLevel MinLevel { get; set; } = LogLevel.Trace;

        /// <summary>
        /// Gets or sets an optional filter predicate that determines whether a log message
        /// for a given category name and <see cref="LogLevel"/> should be logged.
        /// </summary>
#if XUNIT_V3 || (!NETSTANDARD2_0 && !NET462)
        public Func<string, LogLevel, bool>? Filter { get; set; }
#else
        public Func<string, LogLevel, bool> Filter { get; set; }
#endif
    }
}
