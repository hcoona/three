// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass;

/// <summary>
/// Describes a pass processor and its additional inputs and results.
/// </summary>
/// <param name="Name">The symbol naming the processor.</param>
/// <param name="InputKind">The input grammar symbol, or null for a raw input.</param>
/// <param name="OutputKind">The output grammar symbol, or null for a raw output.</param>
/// <param name="ExtraParameterCount">The number of parameters after the input term.</param>
/// <param name="ExtraReturnCount">The number of results in addition to the output term.</param>
public sealed record ProcessorDescriptor(
    Symbol Name,
    Symbol? InputKind,
    Symbol? OutputKind,
    int ExtraParameterCount,
    int ExtraReturnCount);
