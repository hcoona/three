// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace PhiFailureDetector;

/// <summary>
/// Specifies the probability distribution used to model heartbeat inter-arrival times
/// when computing the suspicion level (<c>phi</c>).
/// </summary>
public enum PhiDistribution
{
    /// <summary>
    /// Models heartbeat inter-arrival times with a Gaussian (Normal) distribution
    /// subject to a minimum standard-deviation floor, suited to periodic heartbeats
    /// with network and scheduling jitter (Hayashibara et al., SRDS 2004).
    /// </summary>
    Normal = 0,

    /// <summary>
    /// Models heartbeat inter-arrival times with a memoryless Exponential distribution,
    /// suited to gossip or Poisson arrival processes (Cassandra / CASSANDRA-2597).
    /// </summary>
    Exponential = 1,
}
