// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.Collections.Concurrent;
#if XUNIT_V3
using Xunit;
#else
using Xunit.Abstractions;
#endif

#if XUNIT_V3
namespace Microsoft.Extensions.Logging.Xunit.V3
#else
namespace Microsoft.Extensions.Logging.Xunit
#endif
{
    /// <summary>
    /// Logger provider that creates loggers which output to xUnit test output.
    /// </summary>
    public sealed class XunitLoggerProvider : ILoggerProvider, ISupportExternalScope
    {
        private readonly ITestOutputHelper testOutputHelper;
        private readonly ConcurrentDictionary<string, XunitLogger> loggers =
            new ConcurrentDictionary<string, XunitLogger>(StringComparer.Ordinal);

#if XUNIT_V3 || (!NETSTANDARD2_0 && !NET462)
        private readonly XunitLoggerOptions? options;
        private IExternalScopeProvider? scopeProvider;
#else
        private readonly XunitLoggerOptions options;
        private IExternalScopeProvider scopeProvider;
#endif

        /// <summary>
        /// Initializes a new instance of the <see cref="XunitLoggerProvider"/> class.
        /// </summary>
        /// <param name="testOutputHelper">
        /// The xUnit test output helper used to write log messages.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="testOutputHelper"/> is null.
        /// </exception>
        public XunitLoggerProvider(ITestOutputHelper testOutputHelper)
        {
            this.testOutputHelper = testOutputHelper
                ?? throw new ArgumentNullException(nameof(testOutputHelper));
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="XunitLoggerProvider"/> class
        /// with the specified options.
        /// </summary>
        /// <param name="testOutputHelper">
        /// The xUnit test output helper used to write log messages.
        /// </param>
        /// <param name="options">
        /// The options used to configure created loggers.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="testOutputHelper"/> or <paramref name="options"/> is null.
        /// </exception>
        public XunitLoggerProvider(ITestOutputHelper testOutputHelper, XunitLoggerOptions options)
            : this(testOutputHelper, options, scopeProvider: null)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="XunitLoggerProvider"/> class
        /// with the specified options and external scope provider.
        /// </summary>
        /// <param name="testOutputHelper">
        /// The xUnit test output helper used to write log messages.
        /// </param>
        /// <param name="options">
        /// The options used to configure created loggers.
        /// </param>
        /// <param name="scopeProvider">
        /// An optional external scope provider. When <see langword="null"/> and
        /// <see cref="XunitLoggerOptions.IncludeScopes"/> is <see langword="true"/>,
        /// a default <see cref="LoggerExternalScopeProvider"/> is created.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="testOutputHelper"/> or <paramref name="options"/> is null.
        /// </exception>
        public XunitLoggerProvider(
            ITestOutputHelper testOutputHelper,
            XunitLoggerOptions options,
#if XUNIT_V3 || (!NETSTANDARD2_0 && !NET462)
            IExternalScopeProvider? scopeProvider)
#else
            IExternalScopeProvider scopeProvider)
#endif
        {
            this.testOutputHelper = testOutputHelper
                ?? throw new ArgumentNullException(nameof(testOutputHelper));
            this.options = options
                ?? throw new ArgumentNullException(nameof(options));
            this.scopeProvider = scopeProvider
                ?? (options.IncludeScopes ? new LoggerExternalScopeProvider() : null);
        }

        /// <summary>
        /// Creates a new logger instance for the specified category.
        /// </summary>
        /// <param name="categoryName">
        /// The name of the category for which to create the logger.
        /// </param>
        /// <returns>An <see cref="XunitLogger"/> instance for the specified category.</returns>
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

            return this.loggers.GetOrAdd(
                categoryName,
                name => this.options is null
                    ? new XunitLogger(this.testOutputHelper, name)
                    {
                        ScopeProvider = this.scopeProvider,
                    }
                    : new XunitLogger(
                        this.testOutputHelper,
                        name,
                        this.options,
                        this.scopeProvider));
        }

        /// <inheritdoc />
        public void SetScopeProvider(IExternalScopeProvider scopeProvider)
        {
            this.scopeProvider = scopeProvider;
            foreach (var logger in this.loggers.Values)
            {
                logger.ScopeProvider = scopeProvider;
            }
        }

        /// <summary>
        /// Disposes the logger provider and clears cached loggers.
        /// </summary>
        public void Dispose()
        {
            this.loggers.Clear();
        }
    }
}
