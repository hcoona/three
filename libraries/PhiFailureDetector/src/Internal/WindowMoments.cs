// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace PhiFailureDetector.Internal;

/// <summary>
/// Internal point-in-time snapshot of raw floating-point window moments in seconds.
/// </summary>
internal readonly struct WindowMoments
{
    internal WindowMoments(int count, double meanSeconds, double varianceSeconds)
    {
        this.Count = count;
        this.MeanSeconds = meanSeconds;
        this.VarianceSeconds = varianceSeconds;
    }

    internal int Count { get; }

    internal double MeanSeconds { get; }

    internal double VarianceSeconds { get; }
}
