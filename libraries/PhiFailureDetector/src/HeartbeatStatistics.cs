// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using PhiFailureDetector.Internal;

namespace PhiFailureDetector;

/// <summary>
/// Represents an immutable point-in-time snapshot of observed heartbeat inter-arrival
/// interval statistics within a <see cref="PhiAccrualFailureDetector"/> sliding window.
/// </summary>
/// <param name="SampleCount">
/// The number of heartbeat inter-arrival intervals currently held in the window.
/// </param>
/// <param name="Mean">
/// The sample mean of observed inter-arrival intervals.
/// </param>
/// <param name="StandardDeviation">
/// The population standard deviation of observed inter-arrival intervals.
/// </param>
public readonly record struct HeartbeatStatistics(
    int SampleCount,
    TimeSpan Mean,
    TimeSpan StandardDeviation)
{
    internal static HeartbeatStatistics FromMoments(WindowMoments moments)
    {
        if (moments.Count == 0)
        {
            return default;
        }

        return new HeartbeatStatistics(
            moments.Count,
            PhiMath.ToClampedTimeSpan(moments.MeanSeconds),
            PhiMath.ToClampedTimeSpan(Math.Sqrt(moments.VarianceSeconds)));
    }
}
