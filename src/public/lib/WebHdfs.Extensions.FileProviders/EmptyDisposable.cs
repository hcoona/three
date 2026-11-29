// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace WebHdfs.Extensions.FileProviders
{
    /// <summary>
    /// Provides a reusable empty implementation of <see cref="IDisposable"/> that performs no
    /// operations.
    /// </summary>
    /// <remarks>
    /// This class is used as a placeholder for scenarios where an <see cref="IDisposable"/> is
    /// required
    /// but no actual cleanup is needed, such as in the <see
    /// cref="PollingFileChangeToken.RegisterChangeCallback"/> method.
    /// </remarks>
    internal sealed class EmptyDisposable : IDisposable
    {
        private EmptyDisposable()
        {
        }

        /// <summary>
        /// Gets a singleton instance of the <see cref="EmptyDisposable"/> class.
        /// </summary>
        /// <value>
        /// A reusable instance that can be returned when no disposal action is needed.
        /// </value>
        public static EmptyDisposable Instance { get; } = new EmptyDisposable();

        /// <inheritdoc/>
        public void Dispose()
        {
            // No operation needed
        }
    }
}
