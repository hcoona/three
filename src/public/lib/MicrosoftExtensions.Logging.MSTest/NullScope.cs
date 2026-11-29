// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Microsoft.Extensions.Logging.MSTest
{
    /// <summary>
    /// A scope implementation that does nothing.
    /// </summary>
    internal sealed class NullScope : IDisposable
    {
        private NullScope()
        {
        }

        /// <summary>
        /// Gets the singleton instance of <see cref="NullScope"/>.
        /// </summary>
        public static NullScope Instance { get; } = new NullScope();

        /// <inheritdoc/>
        public void Dispose()
        {
        }
    }
}
