// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace Memoization.Tests
{
    [TestClass]
    [DoNotParallelize]
    public sealed class TestMemoization
    {
        static TestMemoization()
        {
            Memoization.DefaultCache = new MemoryCache(new MemoryCacheOptions());
        }

        [TestMethod]
        public void RecursiveFibonacci_WithoutMemoization_RecomputesSubtrees()
        {
            var counter = 0;
            var fib = YCombinator<int>.Fix(f => x =>
            {
                counter++;
                return x < 2 ? 1 : f(x - 1) + f(x - 2);
            });

            counter = 0;
            Assert.AreEqual(21, fib(7));
            Assert.AreEqual(41, counter);

            counter = 0;
            Assert.AreEqual(21, fib(7));
            Assert.AreEqual(41, counter);
        }

        [TestMethod]
        public void RecursiveFibonacci_WithDefaultCacheMemoization_CachesTopLevelResult()
        {
            var counter = 0;
            var fib = YCombinator<int>.Fix(f => x =>
            {
                counter++;
                return x < 2 ? 1 : f(x - 1) + f(x - 2);
            });
            var memoizedFib = Memoization.Create(fib);

            counter = 0;
            Assert.AreEqual(21, memoizedFib(7));
            Assert.AreEqual(41, counter);

            counter = 0;
            Assert.AreEqual(21, memoizedFib(7));
            Assert.AreEqual(0, counter);
        }

        internal static class YCombinator<T>
        {
            private static Func<Func<Func<T, T>, Func<T, T>>, Func<T, T>> fix =
                f => ((Recursive)(g =>
                    f(x => g(g)(x))))((Recursive)(g => f(x => g(g)(x))));

            private delegate Func<T, T> Recursive(Recursive recursive);

            public static Func<Func<Func<T, T>, Func<T, T>>, Func<T, T>> Fix
            {
                get => fix;
                set => fix = value;
            }
        }
    }
}
