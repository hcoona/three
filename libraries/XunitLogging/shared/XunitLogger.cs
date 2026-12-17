// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.Text;
using Microsoft.Extensions.Logging.Abstractions;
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
    /// Logger implementation that forwards log messages to Xunit's
    /// ITestOutputHelper for test output visibility.
    /// </summary>
    public class XunitLogger : ILogger
    {
        private const string LoglevelPadding = ": ";

        private static readonly string MessagePadding = new string(
            ' ',
            GetLogLevelString(LogLevel.Information).Length + LoglevelPadding.Length);

        private static readonly string NewLineWithMessagePadding =
            Environment.NewLine + MessagePadding;

        [ThreadStatic]
#if XUNIT_V3 || (!NETSTANDARD2_0 && !NET462)
        private static StringBuilder? logBuilder;
#else
        private static StringBuilder logBuilder;
#endif

        private readonly Action<string> writeLine;
#if XUNIT_V3 || (!NETSTANDARD2_0 && !NET462)
        private readonly XunitLoggerOptions? options;
#else
        private readonly XunitLoggerOptions options;
#endif

        /// <summary>
        /// Initializes a new instance of the <see cref="XunitLogger"/> class.
        /// </summary>
        /// <param name="testOutputHelper">The test output helper to write log messages to.</param>
        /// <param name="name">The name of the logger category.</param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when testOutputHelper or name is null.
        /// </exception>
        public XunitLogger(ITestOutputHelper testOutputHelper, string name)
        {
            this.writeLine = (testOutputHelper
                ?? throw new ArgumentNullException(nameof(testOutputHelper))).WriteLine;
            this.Name = name ?? throw new ArgumentNullException(nameof(name));
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="XunitLogger"/> class
        /// with the specified options.
        /// </summary>
        /// <param name="testOutputHelper">The test output helper to write log messages to.</param>
        /// <param name="name">The name of the logger category.</param>
        /// <param name="options">The options used to configure this logger.</param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="testOutputHelper"/>, <paramref name="name"/>,
        /// or <paramref name="options"/> is null.
        /// </exception>
        public XunitLogger(
            ITestOutputHelper testOutputHelper,
            string name,
            XunitLoggerOptions options)
            : this(testOutputHelper, name, options, scopeProvider: null)
        {
        }

        /// <summary>
        /// Initializes a new instance of the <see cref="XunitLogger"/> class
        /// with the specified options and external scope provider.
        /// </summary>
        /// <param name="testOutputHelper">The test output helper to write log messages to.</param>
        /// <param name="name">The name of the logger category.</param>
        /// <param name="options">The options used to configure this logger.</param>
        /// <param name="scopeProvider">
        /// An optional external scope provider. When <see langword="null"/> and
        /// <see cref="XunitLoggerOptions.IncludeScopes"/> is <see langword="true"/>,
        /// a default <see cref="LoggerExternalScopeProvider"/> is created.
        /// </param>
        /// <exception cref="ArgumentNullException">
        /// Thrown when <paramref name="testOutputHelper"/>, <paramref name="name"/>,
        /// or <paramref name="options"/> is null.
        /// </exception>
        public XunitLogger(
            ITestOutputHelper testOutputHelper,
            string name,
            XunitLoggerOptions options,
#if XUNIT_V3 || (!NETSTANDARD2_0 && !NET462)
            IExternalScopeProvider? scopeProvider)
#else
            IExternalScopeProvider scopeProvider)
#endif
            : this(testOutputHelper, name)
        {
            this.options = options ?? throw new ArgumentNullException(nameof(options));
            this.ScopeProvider = scopeProvider
                ?? (options.IncludeScopes ? new LoggerExternalScopeProvider() : null);
        }

        /// <summary>
        /// Gets the name of the logger category.
        /// </summary>
        public string Name { get; }

        /// <summary>
        /// Gets or sets the external scope provider associated with this logger.
        /// </summary>
#if XUNIT_V3 || (!NETSTANDARD2_0 && !NET462)
        internal IExternalScopeProvider? ScopeProvider { get; set; }
#else
        internal IExternalScopeProvider ScopeProvider { get; set; }
#endif

        /// <summary>
        /// Begins a logical operation scope for the logger.
        /// </summary>
        /// <typeparam name="TState">The type of state to begin scope with.</typeparam>
        /// <param name="state">The state to begin scope with.</param>
        /// <returns>
        /// A disposable scope object from the configured <see cref="IExternalScopeProvider"/>,
        /// or <see cref="NullLogger.Instance"/>'s scope when no scope provider is configured.
        /// </returns>
#if XUNIT_V3 || NET11_0_OR_GREATER
        public IDisposable? BeginScope<TState>(TState state)
            where TState : notnull
#else
        public IDisposable BeginScope<TState>(TState state)
#endif
        {
            return this.ScopeProvider?.Push(state) ?? NullLogger.Instance.BeginScope(state);
        }

        /// <summary>
        /// Checks if the given log level is enabled for this logger.
        /// </summary>
        /// <param name="logLevel">The log level to check.</param>
        /// <returns>
        /// <see langword="true"/> if the log level is enabled; otherwise, <see langword="false"/>.
        /// </returns>
        public bool IsEnabled(LogLevel logLevel)
        {
            if (this.options is null)
            {
                return true;
            }

            if (logLevel == LogLevel.None)
            {
                return false;
            }

            if (logLevel < this.options.MinLevel)
            {
                return false;
            }

            if (this.options.Filter != null)
            {
                return this.options.Filter(this.Name, logLevel);
            }

            return true;
        }

        /// <summary>
        /// Writes a log entry to the test output.
        /// </summary>
        /// <typeparam name="TState">The type of the state object.</typeparam>
        /// <param name="logLevel">Entry will be written on this level.</param>
        /// <param name="eventId">Id of the event.</param>
        /// <param name="state">The entry to be written. Can be also an object.</param>
        /// <param name="exception">The exception related to this entry.</param>
        /// <param name="formatter">
        /// Function to create a string message of the state and exception.
        /// </param>
        /// <exception cref="ArgumentNullException">Thrown when formatter is null.</exception>
        public void Log<TState>(
            LogLevel logLevel,
            EventId eventId,
            TState state,
#if XUNIT_V3 || NET11_0_OR_GREATER
            Exception? exception,
            Func<TState, Exception?, string> formatter)
#else
            Exception exception,
            Func<TState, Exception, string> formatter)
#endif
        {
            if (!this.IsEnabled(logLevel))
            {
                return;
            }

#if NET6_0_OR_GREATER
            ArgumentNullException.ThrowIfNull(formatter);
#else
            if (formatter == null)
            {
                throw new ArgumentNullException(nameof(formatter));
            }
#endif

            var message = formatter(state, exception);

            if (!string.IsNullOrEmpty(message) || exception != null)
            {
                this.WriteMessage(logLevel, this.Name, eventId.Id, message, exception);
            }
        }

        /// <summary>
        /// Writes a formatted log message to the test output helper.
        /// </summary>
        /// <param name="logLevel">The log level of the message.</param>
        /// <param name="logName">The name of the logger category.</param>
        /// <param name="eventId">The event identifier for the log entry.</param>
        /// <param name="message">The log message text.</param>
        /// <param name="exception">The exception associated with the log entry, if any.</param>
        /// <exception cref="ArgumentNullException">Thrown when logName is null.</exception>
        public virtual void WriteMessage(
            LogLevel logLevel,
            string logName,
            int eventId,
            string message,
#if XUNIT_V3 || NET11_0_OR_GREATER
            Exception? exception)
#else
            Exception exception)
#endif
        {
#if NET6_0_OR_GREATER
            ArgumentNullException.ThrowIfNull(logName);
#else
            if (logName == null)
            {
                throw new ArgumentNullException(nameof(logName));
            }
#endif

            var logBuilder = XunitLogger.logBuilder;
            XunitLogger.logBuilder = null;

            if (logBuilder == null)
            {
                logBuilder = new StringBuilder();
            }

            // Example:
            // info: ConsoleApp.Program[10]
            //       => Scope1 => Scope2
            //       Request received
            var logLevelString = GetLogLevelString(logLevel);

            // category and event id
            logBuilder.Append(LoglevelPadding);
            logBuilder.Append(logName);
            logBuilder.Append('[');
            logBuilder.Append(eventId);
            logBuilder.AppendLine("]");

            this.AppendScopeInformation(logBuilder);

            if (!string.IsNullOrEmpty(message))
            {
                // message
                logBuilder.Append(MessagePadding);

                var len = logBuilder.Length;
                logBuilder.AppendLine(message);
                logBuilder.Replace(
                    Environment.NewLine,
                    NewLineWithMessagePadding,
                    len,
                    message.Length);
            }

            // Format exception details with proper indentation
            if (exception != null)
            {
                logBuilder.Append(MessagePadding);
                var exceptionString = exception.ToString();
                logBuilder.AppendLine(
                    exceptionString.Replace(
                        Environment.NewLine,
                        NewLineWithMessagePadding));
            }

            if (logBuilder.Length > 0)
            {
                var hasLevel = !string.IsNullOrEmpty(logLevelString);
                var output = logBuilder.ToString().TrimEnd();

                // Write formatted log message to test output
                if (hasLevel)
                {
                    this.writeLine(logLevelString + output);
                }
                else
                {
                    this.writeLine(output);
                }
            }

            logBuilder.Clear();
            if (logBuilder.Capacity > 1024)
            {
                logBuilder.Capacity = 1024;
            }

            XunitLogger.logBuilder = logBuilder;
        }

        private static string GetLogLevelString(LogLevel logLevel)
        {
            switch (logLevel)
            {
                case LogLevel.Trace:
                    return "trce";
                case LogLevel.Debug:
                    return "dbug";
                case LogLevel.Information:
                    return "info";
                case LogLevel.Warning:
                    return "warn";
                case LogLevel.Error:
                    return "fail";
                case LogLevel.Critical:
                    return "crit";
                default:
                    throw new ArgumentOutOfRangeException(nameof(logLevel));
            }
        }

        private void AppendScopeInformation(StringBuilder stringBuilder)
        {
            if (this.options?.IncludeScopes != true || this.ScopeProvider == null)
            {
                return;
            }

            var initialLength = stringBuilder.Length;

            this.ScopeProvider.ForEachScope(
                (scope, state) =>
                {
                    var isFirst = state.InitialLength == state.Builder.Length;
                    state.Builder.Append(isFirst ? MessagePadding + "=> " : " => ").Append(scope);
                },
                new ScopeFormatState(stringBuilder, initialLength));

            if (stringBuilder.Length > initialLength)
            {
                stringBuilder.AppendLine();
            }
        }

        private readonly struct ScopeFormatState
        {
            public ScopeFormatState(StringBuilder builder, int initialLength)
            {
                this.Builder = builder;
                this.InitialLength = initialLength;
            }

            public StringBuilder Builder { get; }

            public int InitialLength { get; }
        }
    }
}
