// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass;

/// <summary>
/// Transforms an input term into an output term.
/// </summary>
/// <typeparam name="TInput">The input term type.</typeparam>
/// <typeparam name="TOutput">The output term type.</typeparam>
public interface IPass<in TInput, out TOutput>
{
    /// <summary>
    /// Runs the pass on the input term.
    /// </summary>
    /// <param name="input">The term to transform.</param>
    /// <returns>The transformed term.</returns>
    TOutput Run(TInput input);
}
