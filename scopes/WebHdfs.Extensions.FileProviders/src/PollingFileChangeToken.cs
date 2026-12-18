// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Diagnostics.CodeAnalysis;
using System.Threading;
using Microsoft.Extensions.Primitives;

namespace WebHdfs.Extensions.FileProviders
{
    [SuppressMessage(
        "Design",
        "CA1001:Types that own disposable fields should be disposable",
        Justification = "The provider and active callback registrations own the polling lifetime.")]
    internal sealed class PollingFileChangeToken : IChangeToken
    {
        private readonly WebHdfsFileProvider provider;
        private readonly Func<HashSet<WebHdfsWatchFilter.SignatureEntry>> observe;
        private readonly HashSet<WebHdfsWatchFilter.SignatureEntry>? baseline;
        private readonly TimeSpan interval;
        private readonly List<Registration> registrations = new List<Registration>();
        private Timer? timer;
        private long lastObservation;
        private bool polling;
        private bool changed;

        public PollingFileChangeToken(
            WebHdfsFileProvider provider,
            Func<HashSet<WebHdfsWatchFilter.SignatureEntry>> observe,
            TimeSpan interval)
        {
            this.provider = provider;
            this.observe = observe;
            this.interval = interval;
            this.baseline = this.TryObserve();
            this.lastObservation = Stopwatch.GetTimestamp();
        }

        public bool HasChanged
        {
            get
            {
                this.PollIfDue(requireRegistration: false);
                lock (this.registrations)
                {
                    return this.changed;
                }
            }
        }

        public bool ActiveChangeCallbacks => true;

        public IDisposable RegisterChangeCallback(Action<object?> callback, object? state)
        {
#if NET6_0_OR_GREATER
            ArgumentNullException.ThrowIfNull(callback);
#else
            if (callback is null)
            {
                throw new ArgumentNullException(nameof(callback));
            }
#endif

            lock (this.registrations)
            {
                if (!this.changed)
                {
                    if (this.provider.IsDisposed)
                    {
                        return EmptyDisposable.Instance;
                    }

                    if (this.timer is null)
                    {
                        if (!this.provider.TrackToken(this))
                        {
                            return EmptyDisposable.Instance;
                        }

                        this.timer = new Timer(
                            static token => ((PollingFileChangeToken)token!)
                                .PollIfDue(requireRegistration: true),
                            this,
                            Timeout.InfiniteTimeSpan,
                            Timeout.InfiniteTimeSpan);
                        this.ArmTimer();
                    }

                    var registration = new Registration(this, callback, state);
                    this.registrations.Add(registration);
                    return registration;
                }
            }

            callback(state);
            return EmptyDisposable.Instance;
        }

        public void StopPolling()
        {
            lock (this.registrations)
            {
                this.StopTimer();
                foreach (var registration in this.registrations)
                {
                    registration.Cancel();
                }

                this.registrations.Clear();
            }
        }

        [SuppressMessage(
            "Design",
            "CA1031:Do not catch general exception types",
            Justification = "Consumer callbacks must leave other registrations deliverable.")]
        private static void DeliverCallbacks(Registration[] registrations)
        {
            foreach (var registration in registrations)
            {
                try
                {
                    registration.Invoke();
                }
                catch (Exception)
                {
                    // Callback code belongs to the consumer.
                }
            }
        }

        private TimeSpan TimeUntilPoll()
        {
            long elapsed = Stopwatch.GetTimestamp() - this.lastObservation;
            double ticksPerTimestamp = (double)TimeSpan.TicksPerSecond / Stopwatch.Frequency;
            long elapsedTicks = (long)(elapsed * ticksPerTimestamp);
            return this.interval - TimeSpan.FromTicks(elapsedTicks);
        }

        private void ArmTimer()
        {
            // The timer takes whole milliseconds and cannot schedule more than uint.MaxValue - 1.
            double delay = Math.Ceiling(this.TimeUntilPoll().TotalMilliseconds);
            this.timer?.Change(
                TimeSpan.FromMilliseconds(Math.Min(uint.MaxValue - 1, Math.Max(1, delay))),
                Timeout.InfiniteTimeSpan);
        }

        private void StopTimer()
        {
            if (this.timer is not null)
            {
                this.timer.Dispose();
                this.timer = null;
                this.provider.UntrackToken(this);
            }
        }

        private void Unregister(Registration registration)
        {
            lock (this.registrations)
            {
                this.registrations.Remove(registration);
                if (this.registrations.Count == 0)
                {
                    this.StopTimer();
                }
            }
        }

        private void PollIfDue(bool requireRegistration)
        {
            lock (this.registrations)
            {
                if (this.changed || this.polling || this.provider.IsDisposed ||
                    (requireRegistration && this.timer is null))
                {
                    return;
                }

                if (this.TimeUntilPoll() > TimeSpan.Zero)
                {
                    this.ArmTimer();
                    return;
                }

                this.polling = true;
            }

            var observation = this.TryObserve();
            Registration[] callbacks;
            lock (this.registrations)
            {
                this.lastObservation = Stopwatch.GetTimestamp();
                this.polling = false;
                if (this.provider.IsDisposed)
                {
                    return;
                }

                if (observation is null ||
                    (this.baseline is not null && this.baseline.SetEquals(observation)))
                {
                    this.ArmTimer();
                    return;
                }

                this.changed = true;
                callbacks = this.registrations.ToArray();
                this.registrations.Clear();
                this.StopTimer();
            }

            DeliverCallbacks(callbacks);
        }

        [SuppressMessage(
            "Design",
            "CA1031:Do not catch general exception types",
            Justification = "Transport faults must leave a timer poll unobserved.")]
        private HashSet<WebHdfsWatchFilter.SignatureEntry>? TryObserve()
        {
            try
            {
                return this.provider.IsDisposed ? null : this.observe();
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                // Keep a valid baseline across observation faults. Null means unobserved.
                return null;
            }
        }

        private sealed class Registration : IDisposable
        {
            private readonly PollingFileChangeToken token;
            private readonly object? state;
            private Action<object?>? callback;

            public Registration(
                PollingFileChangeToken token, Action<object?> callback, object? state)
            {
                this.token = token;
                this.callback = callback;
                this.state = state;
            }

            public void Invoke() =>
                Interlocked.Exchange(ref this.callback, null)?.Invoke(this.state);

            public void Cancel() => Interlocked.Exchange(ref this.callback, null);

            public void Dispose()
            {
                this.Cancel();
                this.token.Unregister(this);
            }
        }
    }
}
