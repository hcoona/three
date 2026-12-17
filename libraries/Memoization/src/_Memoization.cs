// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using Microsoft.Extensions.Caching.Memory;

namespace Memoization
{
    public static partial class Memoization
    {
        /// <summary>
        /// Gets or sets the default memory cache instance used by memoization methods that don't
        /// specify a cache.
        /// </summary>
        /// <value>
        /// The default <see cref="IMemoryCache"/> instance. Must be set before calling any Create
        /// methods
        /// that rely on the default cache, otherwise an <see cref="InvalidOperationException"/>
        /// will be thrown.
        /// </value>
        /// <remarks>
        /// <para>
        /// This property holds process-wide mutable static state. Prefer passing an explicit
        /// <see cref="IMemoryCache"/> instance to <c>Memoization.Create</c> in dependency-injected
        /// applications and parallel test suites to avoid cross-component or cross-test
        /// interference.
        /// </para>
        /// <para>
        /// When used in small scripts or single-instance applications, initialize this property
        /// once during application startup with a <c>MemoryCache</c> configured with appropriate
        /// <c>MemoryCacheOptions</c>.
        /// </para>
        /// </remarks>
        /// <example>
        /// <code>
        /// // Initialize during application startup
        /// Memoization.DefaultCache = new MemoryCache(new MemoryCacheOptions());
        /// </code>
        /// </example>
#if !NETSTANDARD2_0 && !NET462
        public static IMemoryCache? DefaultCache { get; set; }
#else
        public static IMemoryCache DefaultCache { get; set; }
#endif
    }
}
