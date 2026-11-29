// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace PhiFailureDetector;

/// <summary>
/// Represents a linearizable point-in-time evaluation snapshot of a
/// <see cref="PhiAccrualFailureDetector"/> instance.
/// </summary>
/// <param name="Phi">
/// The computed suspicion level (<c>0.0</c> when <paramref name="IsMonitoring"/> is
/// <see langword="false"/>; otherwise a non-negative base-10 log survival value).
/// </param>
/// <param name="IsAvailable">
/// <see langword="true"/> when unmonitored or when <paramref name="Phi"/> is strictly less
/// than <see cref="PhiAccrualFailureDetector.Threshold"/>; otherwise <see langword="false"/>.
/// </param>
/// <param name="IsMonitoring">
/// <see langword="true"/> if at least one heartbeat has been recorded in the current
/// monitoring epoch; otherwise <see langword="false"/>.
/// </param>
/// <param name="Elapsed">
/// The elapsed duration since the most recent heartbeat in this snapshot when
/// <paramref name="IsMonitoring"/> is <see langword="true"/>; otherwise <see langword="null"/>.
/// </param>
/// <param name="Statistics">
/// The sliding-window inter-arrival interval statistics from the same atomic snapshot.
/// </param>
public readonly record struct PhiSnapshot(
    double Phi,
    bool IsAvailable,
    bool IsMonitoring,
    TimeSpan? Elapsed,
    HeartbeatStatistics Statistics);
