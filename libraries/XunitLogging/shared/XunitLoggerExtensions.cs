// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
#if XUNIT_V3
using Xunit;

namespace Microsoft.Extensions.Logging.Xunit.V3
#else
using Microsoft.Extensions.Logging.Xunit;
using Xunit.Abstractions;

namespace Microsoft.Extensions.Logging
#endif
{
    /// <summary>
    /// Extension methods for registering <see cref="XunitLoggerProvider"/>
    /// with <see cref="ILoggingBuilder"/>.
    /// </summary>
    public static class XunitLoggerExtensions
    {
        /// <summary>
        /// Adds an xUnit logger provider that forwards log messages to
        /// <paramref name="testOutputHelper"/>.
        /// </summary>
        /// <param name="builder">The <see cref="ILoggingBuilder"/> to use.</param>
        /// <param name="testOutputHelper">
        /// The xUnit test output helper used to write log messages.
        /// </param>
        /// <returns>
        /// The <see cref="ILoggingBuilder"/> so that additional calls can be chained.
        /// </returns>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="builder"/> or <paramref name="testOutputHelper"/> is null.
        /// </exception>
        public static ILoggingBuilder AddXunit(
            this ILoggingBuilder builder,
            ITestOutputHelper testOutputHelper)
        {
            return AddXunit(builder, testOutputHelper, new XunitLoggerOptions());
        }

        /// <summary>
        /// Adds an xUnit logger provider that forwards log messages at or above
        /// <paramref name="minLevel"/> to <paramref name="testOutputHelper"/>.
        /// </summary>
        /// <param name="builder">The <see cref="ILoggingBuilder"/> to use.</param>
        /// <param name="testOutputHelper">
        /// The xUnit test output helper used to write log messages.
        /// </param>
        /// <param name="minLevel">The minimum <see cref="LogLevel"/> to be logged.</param>
        /// <returns>
        /// The <see cref="ILoggingBuilder"/> so that additional calls can be chained.
        /// </returns>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="builder"/> or <paramref name="testOutputHelper"/> is null.
        /// </exception>
        public static ILoggingBuilder AddXunit(
            this ILoggingBuilder builder,
            ITestOutputHelper testOutputHelper,
            LogLevel minLevel)
        {
            return AddXunit(
                builder,
                testOutputHelper,
                new XunitLoggerOptions { MinLevel = minLevel });
        }

        /// <summary>
        /// Adds an xUnit logger provider configured with <paramref name="configure"/>
        /// that forwards log messages to <paramref name="testOutputHelper"/>.
        /// </summary>
        /// <param name="builder">The <see cref="ILoggingBuilder"/> to use.</param>
        /// <param name="testOutputHelper">
        /// The xUnit test output helper used to write log messages.
        /// </param>
        /// <param name="configure">
        /// A delegate to configure <see cref="XunitLoggerOptions"/>.
        /// </param>
        /// <returns>
        /// The <see cref="ILoggingBuilder"/> so that additional calls can be chained.
        /// </returns>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="builder"/>, <paramref name="testOutputHelper"/>,
        /// or <paramref name="configure"/> is null.
        /// </exception>
        public static ILoggingBuilder AddXunit(
            this ILoggingBuilder builder,
            ITestOutputHelper testOutputHelper,
            Action<XunitLoggerOptions> configure)
        {
#if NET6_0_OR_GREATER
            ArgumentNullException.ThrowIfNull(configure);
#else
            if (configure is null)
            {
                throw new ArgumentNullException(nameof(configure));
            }
#endif

            var options = new XunitLoggerOptions();
            configure(options);
            return AddXunit(builder, testOutputHelper, options);
        }

        /// <summary>
        /// Adds an xUnit logger provider with the specified <paramref name="options"/>
        /// that forwards log messages to <paramref name="testOutputHelper"/>.
        /// </summary>
        /// <param name="builder">The <see cref="ILoggingBuilder"/> to use.</param>
        /// <param name="testOutputHelper">
        /// The xUnit test output helper used to write log messages.
        /// </param>
        /// <param name="options">
        /// The <see cref="XunitLoggerOptions"/> used to configure the provider.
        /// </param>
        /// <returns>
        /// The <see cref="ILoggingBuilder"/> so that additional calls can be chained.
        /// </returns>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="builder"/>, <paramref name="testOutputHelper"/>,
        /// or <paramref name="options"/> is null.
        /// </exception>
        public static ILoggingBuilder AddXunit(
            this ILoggingBuilder builder,
            ITestOutputHelper testOutputHelper,
            XunitLoggerOptions options)
        {
#if NET6_0_OR_GREATER
            ArgumentNullException.ThrowIfNull(builder);
            ArgumentNullException.ThrowIfNull(testOutputHelper);
            ArgumentNullException.ThrowIfNull(options);
#else
            if (builder is null)
            {
                throw new ArgumentNullException(nameof(builder));
            }

            if (testOutputHelper is null)
            {
                throw new ArgumentNullException(nameof(testOutputHelper));
            }

            if (options is null)
            {
                throw new ArgumentNullException(nameof(options));
            }
#endif

#pragma warning disable CA2000 // LoggerFactory owns and disposes the registered ILoggerProvider.
            builder.AddProvider(new XunitLoggerProvider(testOutputHelper, options));
#pragma warning restore CA2000
            return builder;
        }
    }
}
