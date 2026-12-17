// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass;

/// <summary>
/// Creates strongly typed pass pipelines.
/// </summary>
public static class Pipeline
{
    /// <summary>
    /// Creates an empty pipeline that returns its input unchanged.
    /// </summary>
    /// <typeparam name="T">The type of the pipeline input.</typeparam>
    /// <returns>The empty pipeline.</returns>
    public static Pipeline<T, T> Start<T>() => new(static input => input, []);
}
