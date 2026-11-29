// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// This file is part of OneDotNet.
//
// OneDotNet is free software: you can redistribute it and/or modify it under
// the terms of the GNU General Public License as published by the Free
// Software Foundation, either version 3 of the License, or (at your option)
// any later version.
//
// OneDotNet is distributed in the hope that it will be useful, but WITHOUT ANY
// WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
// FOR A PARTICULAR PURPOSE. See the GNU General Public License for more
// details.
//
// You should have received a copy of the GNU General Public License along with
// OneDotNet. If not, see <https://www.gnu.org/licenses/>.

using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Time.Testing;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace PhiFailureDetector.UnitTest;

/// <summary>
/// End-to-end distributed heartbeat scenario tests for <see cref="PhiAccrualFailureDetector"/>.
/// </summary>
[TestClass]
public sealed class PhiAccrualFailureDetectorScenarioTests(TestContext testContext)
{
    private const int BatchCount = 20;
    private const int OperationsPerBatch = 100;

    [TestMethod]
    public void IdlePeer_BeforeFirstHeartbeat_RemainsAvailableWithZeroSuspicion()
    {
        var clock = new FakeTimeProvider();
        var detector = new PhiAccrualFailureDetector(
            new PhiAccrualFailureDetectorOptions { Threshold = 8.0 },
            clock);

        var initial = detector.Evaluate();
        Assert.IsFalse(initial.IsMonitoring);
        Assert.IsNull(initial.Elapsed);
        Assert.AreEqual(0.0, initial.Phi);
        Assert.IsTrue(initial.IsAvailable);
        Assert.AreEqual(0.0, detector.GetPhi());
        Assert.IsTrue(detector.IsAvailable());
        Assert.AreEqual(0, initial.Statistics.SampleCount);
        Assert.AreEqual(TimeSpan.Zero, initial.Statistics.Mean);
        Assert.AreEqual(TimeSpan.Zero, initial.Statistics.StandardDeviation);

        clock.Advance(TimeSpan.FromHours(6));

        var afterHours = detector.Evaluate();
        Assert.IsFalse(afterHours.IsMonitoring);
        Assert.IsNull(afterHours.Elapsed);
        Assert.AreEqual(0.0, afterHours.Phi);
        Assert.IsTrue(afterHours.IsAvailable);
        Assert.AreEqual(0.0, detector.GetPhi());
        Assert.IsTrue(detector.IsAvailable());
    }

    [TestMethod]
    public void SingleHeartbeatBootstrap_PeerCrashesImmediately_AccruesSuspicionWithoutNaN()
    {
        var baseOptions = new PhiAccrualFailureDetectorOptions
        {
            Threshold = 8.0,
            InitialHeartbeatEstimate = TimeSpan.FromSeconds(1),
            MinStandardDeviation = TimeSpan.FromMilliseconds(100),
        };

        foreach (var distribution in new[] { PhiDistribution.Normal, PhiDistribution.Exponential })
        {
            var clock = new FakeTimeProvider();
            var detector = new PhiAccrualFailureDetector(
                baseOptions with { Distribution = distribution },
                clock);

            detector.RecordHeartbeat();

            var atArrival = detector.Evaluate();
            Assert.IsTrue(atArrival.IsMonitoring);
            Assert.AreEqual(TimeSpan.Zero, atArrival.Elapsed);
            Assert.AreEqual(0, atArrival.Statistics.SampleCount);
            Assert.IsFalse(double.IsNaN(atArrival.Phi));
            Assert.IsGreaterThanOrEqualTo(0.0, atArrival.Phi);
            Assert.IsTrue(atArrival.IsAvailable);

            clock.Advance(TimeSpan.FromMilliseconds(500));
            var early = detector.Evaluate();
            Assert.AreEqual(TimeSpan.FromMilliseconds(500), early.Elapsed);
            Assert.IsGreaterThanOrEqualTo(atArrival.Phi, early.Phi);
            Assert.IsTrue(early.IsAvailable);

            clock.Advance(TimeSpan.FromSeconds(2));
            var mid = detector.Evaluate();
            Assert.IsGreaterThan(early.Phi, mid.Phi);

            clock.Advance(TimeSpan.FromSeconds(20));
            var crashed = detector.Evaluate();
            Assert.IsFalse(double.IsNaN(crashed.Phi));
            Assert.IsGreaterThan(8.0, crashed.Phi);
            Assert.IsFalse(crashed.IsAvailable);
            Assert.IsFalse(detector.IsAvailable());
        }
    }

    [TestMethod]
    public void SteadyStateCluster_HigherJitterCushionsSuspicionWhileCrashRecovers()
    {
        var options = new PhiAccrualFailureDetectorOptions
        {
            Threshold = 8.0,
            MinStandardDeviation = TimeSpan.FromMilliseconds(10),
            Distribution = PhiDistribution.Normal,
        };

        var clock = new FakeTimeProvider();
        var lowJitterPeer = new PhiAccrualFailureDetector(options, clock);
        lowJitterPeer.RecordHeartbeat();

        // Feed 40 intervals with identical 100 ms mean, but +/- 5 ms vs +/- 45 ms jitter.
        for (var i = 0; i < 20; i++)
        {
            clock.Advance(TimeSpan.FromMilliseconds(95));
            lowJitterPeer.RecordHeartbeat();
            clock.Advance(TimeSpan.FromMilliseconds(105));
            lowJitterPeer.RecordHeartbeat();
        }

        var highClock = new FakeTimeProvider();
        var highJitterPeer = new PhiAccrualFailureDetector(options, highClock);
        highJitterPeer.RecordHeartbeat();
        for (var i = 0; i < 20; i++)
        {
            highClock.Advance(TimeSpan.FromMilliseconds(55));
            highJitterPeer.RecordHeartbeat();
            highClock.Advance(TimeSpan.FromMilliseconds(145));
            highJitterPeer.RecordHeartbeat();
        }

        var lowStats = lowJitterPeer.Evaluate().Statistics;
        var highStats = highJitterPeer.Evaluate().Statistics;
        Assert.AreEqual(TimeSpan.FromMilliseconds(100), lowStats.Mean);
        Assert.AreEqual(TimeSpan.FromMilliseconds(100), highStats.Mean);
        Assert.IsLessThan(highStats.StandardDeviation, lowStats.StandardDeviation);

        // At 180 ms silence, low-jitter peer is suspected while high-jitter peer stays healthy.
        clock.Advance(TimeSpan.FromMilliseconds(180));
        highClock.Advance(TimeSpan.FromMilliseconds(180));

        Assert.IsFalse(lowJitterPeer.IsAvailable());
        Assert.IsTrue(highJitterPeer.IsAvailable());

        // Sustained silence eventually marks the high-jitter peer unavailable as well.
        highClock.Advance(TimeSpan.FromSeconds(1));
        Assert.IsFalse(highJitterPeer.IsAvailable());

        // When a delayed heartbeat arrives, suspicion drops immediately and availability recovers.
        lowJitterPeer.RecordHeartbeat();
        Assert.IsTrue(lowJitterPeer.IsAvailable());
    }

    [TestMethod]
    public void AcceptableHeartbeatPause_ToleratesTransientGcStallWithoutFalsePositive()
    {
        var clock = new FakeTimeProvider();
        var strictOptions = new PhiAccrualFailureDetectorOptions
        {
            Threshold = 8.0,
            AcceptableHeartbeatPause = TimeSpan.Zero,
            MinStandardDeviation = TimeSpan.FromMilliseconds(50),
        };
        var strictDetector = new PhiAccrualFailureDetector(strictOptions, clock);
        var pauseTolerantDetector = new PhiAccrualFailureDetector(
            strictOptions with { AcceptableHeartbeatPause = TimeSpan.FromSeconds(3) },
            clock);

        strictDetector.RecordHeartbeat();
        pauseTolerantDetector.RecordHeartbeat();

        for (var i = 0; i < 30; i++)
        {
            clock.Advance(TimeSpan.FromMilliseconds(100));
            strictDetector.RecordHeartbeat();
            pauseTolerantDetector.RecordHeartbeat();
        }

        // Simulate a 2.5-second full-GC / transient packet pause.
        clock.Advance(TimeSpan.FromMilliseconds(2500));

        Assert.IsFalse(strictDetector.IsAvailable());
        Assert.IsTrue(pauseTolerantDetector.IsAvailable());

        // Sustained crash well past the 3-second pause cushion still triggers detection.
        clock.Advance(TimeSpan.FromSeconds(5));
        Assert.IsFalse(pauseTolerantDetector.IsAvailable());
    }

    [TestMethod]
    public void SlidingWindowAndReset_AdaptsToCadenceChangeAndClearsAcrossPeerReboot()
    {
        var clock = new FakeTimeProvider();
        var detector = new PhiAccrualFailureDetector(
            new PhiAccrualFailureDetectorOptions
            {
                Threshold = 8.0,
                MaxSampleSize = 16,
                MinStandardDeviation = TimeSpan.FromMilliseconds(20),
            },
            clock);

        detector.RecordHeartbeat();
        for (var i = 0; i < 16; i++)
        {
            clock.Advance(TimeSpan.FromMilliseconds(50));
            detector.RecordHeartbeat();
        }

        var fastCadence = detector.Evaluate().Statistics;
        Assert.AreEqual(16, fastCadence.SampleCount);
        Assert.AreEqual(TimeSpan.FromMilliseconds(50), fastCadence.Mean);

        // Peer reconfigures its heartbeat interval to 500 ms; window evicts old 50 ms samples.
        for (var i = 0; i < 16; i++)
        {
            clock.Advance(TimeSpan.FromMilliseconds(500));
            detector.RecordHeartbeat();
        }

        var slowCadence = detector.Evaluate().Statistics;
        Assert.AreEqual(16, slowCadence.SampleCount);
        Assert.AreEqual(TimeSpan.FromMilliseconds(500), slowCadence.Mean);
        Assert.AreEqual(TimeSpan.Zero, slowCadence.StandardDeviation);

        // 400 ms elapsed would fail under 50 ms cadence, but stays healthy under 500 ms cadence.
        clock.Advance(TimeSpan.FromMilliseconds(400));
        Assert.IsTrue(detector.IsAvailable());

        // Peer reboots and starts a fresh incarnation epoch.
        detector.Reset();
        var resetSnapshot = detector.Evaluate();
        Assert.IsFalse(resetSnapshot.IsMonitoring);
        Assert.IsNull(resetSnapshot.Elapsed);
        Assert.AreEqual(0, resetSnapshot.Statistics.SampleCount);
        Assert.AreEqual(0.0, resetSnapshot.Phi);
        Assert.IsTrue(resetSnapshot.IsAvailable);
        Assert.AreEqual(0.0, detector.GetPhi());
        Assert.IsTrue(detector.IsAvailable());
    }

    [TestMethod]
    public void ExponentialGossipAndMultiDaySilence_PreservesBase10ScaleAndFailsClosed()
    {
        var clock = new FakeTimeProvider();
        var detector = new PhiAccrualFailureDetector(
            new PhiAccrualFailureDetectorOptions
            {
                Threshold = 8.0,
                Distribution = PhiDistribution.Exponential,
            },
            clock);

        detector.RecordHeartbeat();

        // Use 10 s gossip intervals (exceeding the ~3.037 s 64-bit tick-squaring limit on 1 GHz).
        for (var i = 0; i < 25; i++)
        {
            clock.Advance(TimeSpan.FromSeconds(10));
            detector.RecordHeartbeat();
        }

        Assert.AreEqual(TimeSpan.FromSeconds(10), detector.Evaluate().Statistics.Mean);

        // In base-10 Exponential mode, phi == 8.0 occurs at elapsed = 8 * ln(10) * mean (~184.2 s).
        clock.Advance(TimeSpan.FromSeconds(180));
        Assert.IsTrue(detector.IsAvailable());
        Assert.IsLessThan(8.0, detector.GetPhi());

        clock.Advance(TimeSpan.FromSeconds(5));
        Assert.IsFalse(detector.IsAvailable());
        Assert.IsGreaterThan(8.0, detector.GetPhi());

        // Multi-day silence never produces NaN or < 0 and fails closed (IsAvailable == false).
        clock.Advance(TimeSpan.FromDays(14));
        var extremePhi = detector.GetPhi();
        Assert.IsFalse(double.IsNaN(extremePhi));
        Assert.IsGreaterThan(8.0, extremePhi);
        Assert.IsFalse(detector.IsAvailable());
    }

    [TestMethod]
    public Task ConcurrentHeartbeatsAndQueries_PreserveAvailability()
    {
        var clock = new FakeTimeProvider();
        var detector = new PhiAccrualFailureDetector(
            new PhiAccrualFailureDetectorOptions
            {
                Threshold = 8.0,
                MaxSampleSize = 32,
                MinStandardDeviation = TimeSpan.FromMilliseconds(20),
                InitialHeartbeatEstimate = TimeSpan.FromMilliseconds(50),
            },
            clock);
        detector.RecordHeartbeat();

        return RunConcurrentBatches(
            write: step =>
            {
                clock.Advance(TimeSpan.FromMilliseconds(10 + (step % 5)));
                detector.RecordHeartbeat();
            },
            read: _ =>
            {
                var snapshot = detector.Evaluate();
                Assert.IsTrue(snapshot.IsMonitoring);
                Assert.IsTrue(snapshot.Elapsed >= TimeSpan.Zero);
                Assert.IsTrue(double.IsFinite(snapshot.Phi) && snapshot.Phi >= 0.0
                    && snapshot.Phi < detector.Threshold, $"Unexpected snapshot: {snapshot}");
                Assert.IsTrue(snapshot.IsAvailable);

                var phi = detector.GetPhi();
                Assert.IsTrue(double.IsFinite(phi) && phi >= 0.0 && phi < detector.Threshold,
                    $"Unexpected scalar phi: {phi}");
                Assert.IsTrue(detector.IsAvailable());
            });
    }

    [TestMethod]
    public Task ConcurrentHeartbeatsResetsAndQueries_PreserveSnapshotInvariants()
    {
        var clock = new FakeTimeProvider();
        var referenceClock = new FakeTimeProvider();
        var options = new PhiAccrualFailureDetectorOptions { Threshold = 8.0, MaxSampleSize = 32 };
        var detector = new PhiAccrualFailureDetector(options, clock);
        var reference = new PhiAccrualFailureDetector(options, referenceClock);

        // Each step advances the clock, records a heartbeat and may reset. Each
        // batch also has one checkpoint reset. Index zero is the initial state.
        var expected = new PhiSnapshot[1 + BatchCount * (OperationsPerBatch * 3 + 1)];
        expected[0] = reference.Evaluate();
        var started = 0;
        var completed = 0;
        var needsBootstrap = true;

        void ApplyMutation(Action applyToReference, Action applyToDetector)
        {
            int next = completed + 1;
            applyToReference();
            expected[next] = reference.Evaluate();
            Volatile.Write(ref started, next);
            applyToDetector();
            Volatile.Write(ref completed, next);
        }

        void Reset()
        {
            ApplyMutation(reference.Reset, detector.Reset);
            needsBootstrap = true;
        }

        return RunConcurrentBatches(
            write: step =>
            {
                var interval = TimeSpan.FromMilliseconds(10 + (step % 7));
                ApplyMutation(() => referenceClock.Advance(interval),
                    () => clock.Advance(interval));
                ApplyMutation(reference.RecordHeartbeat, detector.RecordHeartbeat);
                if (needsBootstrap)
                {
                    var bootstrap = detector.Evaluate();
                    Assert.IsTrue(bootstrap.IsMonitoring);
                    Assert.AreEqual(TimeSpan.Zero, bootstrap.Elapsed);
                    Assert.AreEqual(default, bootstrap.Statistics);
                    needsBootstrap = false;
                }

                if (step % 37 == 0)
                {
                    Reset();
                }
            },
            reset: Reset,
            read: expectReset =>
            {
                // The completed prefix is a lower bound at invocation. The last
                // started mutation at return is an upper bound, including in-flight work.
                int first = Volatile.Read(ref completed);
                var snapshot = detector.Evaluate();
                int last = Volatile.Read(ref started);
                Assert.IsGreaterThanOrEqualTo(0,
                    Array.IndexOf(expected, snapshot, first, last - first + 1),
                    $"Snapshot {snapshot} is outside the sequential history [{first}, {last}].");

                if (expectReset)
                {
                    Assert.IsFalse(snapshot.IsMonitoring, $"Expected reset snapshot: {snapshot}");
                }

                Assert.IsTrue(!double.IsNaN(snapshot.Phi) && snapshot.Phi >= 0.0,
                    $"Unexpected phi: {snapshot}");
                Assert.AreEqual(snapshot.Phi < detector.Threshold, snapshot.IsAvailable);
                Assert.AreEqual(snapshot.Elapsed.HasValue, snapshot.IsMonitoring);
                if (snapshot.IsMonitoring)
                {
                    Assert.IsTrue(snapshot.Elapsed >= TimeSpan.Zero);
                }
                else
                {
                    Assert.AreEqual(0.0, snapshot.Phi);
                    Assert.AreEqual(default, snapshot.Statistics);
                }

                var stats = snapshot.Statistics;
                Assert.IsTrue(stats.SampleCount is >= 0 and <= 32
                    && stats.Mean >= TimeSpan.Zero && stats.StandardDeviation >= TimeSpan.Zero,
                    $"Invalid statistics: {stats}");
            });
    }

    private async Task RunConcurrentBatches(Action<int> write, Action<bool> read,
        Action? reset = null)
    {
        const int workerCount = 5;
        const int midpoint = OperationsPerBatch / 2;
        var completedHeartbeats = 0;
        var deadline = TimeSpan.FromSeconds(15);
        var stages = new string?[workerCount];
        var cancellation = CancellationTokenSource.CreateLinkedTokenSource(
            testContext.CancellationToken);
        var token = cancellation.Token;
        var barrier = new Barrier(workerCount, phase =>
        {
            if (phase.CurrentPhaseNumber == 0)
            {
                cancellation.CancelAfter(deadline);
            }
        });

        void WaitAtBarrier(int worker, string stage)
        {
            Volatile.Write(ref stages[worker], stage);
            barrier.SignalAndWait(token);
        }

        string Progress() => string.Join(", ", Enumerable.Range(0, workerCount)
            .Select(worker =>
                $"{WorkerName(worker)}: {Volatile.Read(ref stages[worker]) ?? "queued"}"));

        static string WorkerName(int worker) => worker == 0 ? "writer" : $"reader {worker}";

        void RunWorker(int worker)
        {
            bool isWriter = worker == 0;

            void RunOperations(int firstStep, int endStep)
            {
                for (var step = firstStep; step < endStep; step++)
                {
                    token.ThrowIfCancellationRequested();
                    if (isWriter)
                    {
                        write(step);
                        Volatile.Write(ref completedHeartbeats, step);
                    }
                    else
                    {
                        read(false);
                    }
                }
            }

            WaitAtBarrier(worker, "waiting for workers");
            for (var batch = 1; batch <= BatchCount; batch++)
            {
                int firstStep = ((batch - 1) * OperationsPerBatch) + 1;
                int checkpointStep = firstStep + midpoint;
                int endStep = firstStep + OperationsPerBatch;
                int previousHeartbeats = 0;
                if (!isWriter)
                {
                    previousHeartbeats = Volatile.Read(ref completedHeartbeats);
                    read(false);
                }

                WaitAtBarrier(worker, $"batch {batch}: ready");
                Volatile.Write(ref stages[worker], $"batch {batch}: first half");
                RunOperations(firstStep, checkpointStep);
                if (isWriter)
                {
                    reset?.Invoke();
                }

                // Both halves allow concurrent operations. The writer waits at the
                // checkpoint until every reader has observed progress inside this batch.
                WaitAtBarrier(worker, $"batch {batch}: checkpoint reached");
                if (!isWriter)
                {
                    read(reset is not null);
                    int heartbeats = Volatile.Read(ref completedHeartbeats) - previousHeartbeats;
                    Assert.AreEqual(midpoint, heartbeats,
                        $"Reader {worker} saw unexpected heartbeat progress in batch {batch}.");
                }

                WaitAtBarrier(worker, $"batch {batch}: checkpoint observed");
                Volatile.Write(ref stages[worker], $"batch {batch}: second half");
                RunOperations(checkpointStep, endStep);
                WaitAtBarrier(worker, $"batch {batch}: finished");
            }

            Volatile.Write(ref stages[worker], "done");
        }

        Task StartWorker(int worker)
        {
            var result = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var thread = new Thread(() =>
            {
                try
                {
                    RunWorker(worker);
                    result.SetResult();
                }
                catch (OperationCanceledException) when (token.IsCancellationRequested)
                {
                    result.SetCanceled(token);
                }
                catch (Exception exception)
                {
                    cancellation.Cancel();
                    result.SetException(new InvalidOperationException(
                        $"{WorkerName(worker)} failed. Worker progress: {Progress()}", exception));
                }
            })
            {
                IsBackground = true,
                Name = $"Phi scenario {WorkerName(worker)}",
            };
            try
            {
                thread.Start();
            }
            catch (Exception exception)
            {
                cancellation.Cancel();
                result.SetException(new InvalidOperationException(
                    $"Could not start {WorkerName(worker)}.", exception));
            }

            return result.Task;
        }

        async Task FinishWorkersAsync(Task workers)
        {
            using (cancellation)
            using (barrier)
            {
                await workers.ConfigureAwait(false);
            }
        }

        cancellation.CancelAfter(deadline);
        var completion = Task.WhenAll(Enumerable.Range(0, workerCount).Select(StartWorker));
        try
        {
            await FinishWorkersAsync(completion)
                .WaitAsync(deadline + deadline + TimeSpan.FromSeconds(5),
                    testContext.CancellationToken)
                .ConfigureAwait(false);
        }
        catch (Exception exception)
        {
            // Keep every worker failure, including the original fault that canceled its peers.
            throw new InvalidOperationException(
                $"Concurrent scenario failed. Worker progress: {Progress()}",
                completion.Exception ?? exception);
        }
    }

    [TestMethod]
    public void SubHundredNanosecondClockAndSubMsStats_PreserveProgressAndPrecision()
    {
        var clock = new NanosecondTimeProvider();
        var detector = new PhiAccrualFailureDetector(
            new PhiAccrualFailureDetectorOptions
            {
                Threshold = 8.0,
                MinStandardDeviation = TimeSpan.FromTicks(100), // 10 us
                InitialHeartbeatEstimate = TimeSpan.FromTicks(1_000), // 100 us
            },
            clock);

        detector.RecordHeartbeat();

        // Advance in 50 ns steps (< 100 ns TimeSpan tick): each RecordHeartbeat must still
        // advance lastTimestamp rather than letting sub-100 ns deltas accumulate stale drift,
        // and GetPhi() evaluates against the unrounded 50 ns double mean in WindowMoments.
        for (var i = 0; i < 10; i++)
        {
            clock.AdvanceNanoseconds(50);
            detector.RecordHeartbeat();
        }

        Assert.AreEqual(10, detector.Evaluate().Statistics.SampleCount);
        clock.AdvanceNanoseconds(50);
        Assert.IsTrue(detector.IsAvailable());

        // Also verify 100 us intervals preserve exact sub-millisecond TimeSpan.Mean across TFMs.
        detector.Reset();
        detector.RecordHeartbeat();
        clock.AdvanceNanoseconds(100_000); // 100 us = 1000 TimeSpan ticks
        detector.RecordHeartbeat();

        Assert.AreEqual(TimeSpan.FromTicks(1_000), detector.Evaluate().Statistics.Mean);
    }

    [TestMethod]
    public void Constructor_InvalidOptionsOrTimeProvider_ThrowsArgumentOutOfRangeException()
    {
        PhiAccrualFailureDetectorOptions[] invalidCases =
        [
            new() { Threshold = 0.0 },
            new() { Threshold = -1.0 },
            new() { Threshold = 1000.01 },
            new() { Threshold = double.NaN },
            new() { Threshold = double.PositiveInfinity },
            new() { MaxSampleSize = 0 },
            new() { MinStandardDeviation = TimeSpan.Zero },
            new() { MinStandardDeviation = TimeSpan.FromDays(1) + TimeSpan.FromTicks(1) },
            new() { MinStandardDeviation = TimeSpan.MaxValue },
            new() { AcceptableHeartbeatPause = TimeSpan.FromTicks(-1) },
            new() { AcceptableHeartbeatPause = TimeSpan.FromDays(1) + TimeSpan.FromTicks(1) },
            new() { AcceptableHeartbeatPause = TimeSpan.MaxValue },
            new() { InitialHeartbeatEstimate = TimeSpan.Zero },
            new() { InitialHeartbeatEstimate = TimeSpan.FromDays(1) + TimeSpan.FromTicks(1) },
            new() { InitialHeartbeatEstimate = TimeSpan.MaxValue },
            new() { Distribution = (PhiDistribution)99 },
        ];

        foreach (var invalid in invalidCases)
        {
            var ex = Assert.ThrowsExactly<ArgumentOutOfRangeException>(
                () => _ = new PhiAccrualFailureDetector(invalid));
            Assert.AreEqual("options", ex.ParamName);
        }

        var providerEx = Assert.ThrowsExactly<ArgumentOutOfRangeException>(
            () => _ = new PhiAccrualFailureDetector(timeProvider: new ZeroFrequencyTimeProvider()));
        Assert.AreEqual("timeProvider", providerEx.ParamName);
    }

    private sealed class ZeroFrequencyTimeProvider : TimeProvider
    {
        public override long TimestampFrequency => 0L;
    }

    private sealed class NanosecondTimeProvider : TimeProvider
    {
        private long timestampNanoseconds = -500;

        public override long TimestampFrequency => 1_000_000_000L;

        public override long GetTimestamp() => Interlocked.Read(ref this.timestampNanoseconds);

        public void AdvanceNanoseconds(long deltaNanoseconds)
        {
            _ = Interlocked.Add(ref this.timestampNanoseconds, deltaNanoseconds);
        }
    }
}
