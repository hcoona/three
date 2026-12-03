// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass;

/// <summary>
/// Indicates which execution boundary produced a trace event.
/// </summary>
public enum PassTracePhase
{
    /// <summary>
    /// The pass or processor is about to run.
    /// </summary>
    Enter,

    /// <summary>
    /// The pass or processor finished and produced a result.
    /// </summary>
    Exit,
}
