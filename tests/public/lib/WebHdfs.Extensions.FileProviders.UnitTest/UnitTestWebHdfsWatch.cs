// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

#nullable enable

using System;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.FileProviders;
using Microsoft.Extensions.Primitives;
using Xunit;

namespace WebHdfs.Extensions.FileProviders.UnitTest
{
    public class UnitTestWebHdfsWatch
    {
        private const string ExactWatchTarget = "/webhdfs/v1/app/file?op=GETFILESTATUS";

        private static readonly Uri NameNodeUri = new Uri("https://namenode.test");
        private static readonly TimeSpan PollingInterval = TimeSpan.FromMilliseconds(20);
        private static readonly TimeSpan TestTimeout = TimeSpan.FromSeconds(10);
        private static readonly string[] ExactWatchOperationTargets =
        {
            ExactWatchTarget,
            ExactWatchTarget,
        };

        [Theory]
        [InlineData("")]
        [InlineData("/")]
        [InlineData("sub/..")]
        [InlineData("sub/")]
        [InlineData("**")]
        [InlineData("**.txt")]
        [InlineData("sub/**.txt")]
        [InlineData("dir*/file")]
        [InlineData("sub/../a*")]
        [InlineData("../a*")]
        public void InvalidOrRecursiveWatchHasNoTransportEffects(string filter)
        {
            using var transport = new WebHdfsTestTransport(_ => WebHdfsTestTransport.FileStatus());
            using var provider = CreateProvider(transport);

            Assert.Same(NullChangeToken.Singleton, provider.Watch(filter));
            Assert.Empty(transport.RequestUris);
        }

        [Theory]
        [InlineData(0)]
        [InlineData(-1)]
        public void NonpositiveIntervalsDisableWatchWithoutObservation(int milliseconds)
        {
            using var transport = new WebHdfsTestTransport(_ => WebHdfsTestTransport.FileStatus());
            using var provider = CreateProvider(transport);
            provider.DefaultPollingInterval = TimeSpan.FromMilliseconds(milliseconds);

            Assert.Same(NullChangeToken.Singleton, provider.Watch("file"));
            Assert.Same(
                NullChangeToken.Singleton,
                provider.Watch("*.txt", TimeSpan.FromMilliseconds(milliseconds)));
            Assert.Empty(transport.RequestUris);
        }

        [Theory]
        [InlineData("identity")]
        [InlineData("length")]
        [InlineData("mtime")]
        [InlineData("kind")]
        [InlineData("creation")]
        [InlineData("deletion")]
        public async Task ExactWatchLatchesForEachObservableSignatureChange(string change)
        {
            int requests = 0;
            using var transport = new WebHdfsTestTransport(_ =>
            {
                if (Interlocked.Increment(ref requests) == 1)
                {
                    return change == "creation"
                        ? Missing()
                        : WebHdfsTestTransport.FileStatus(length: 0, fileId: 1);
                }

                return change switch
                {
                    "identity" => WebHdfsTestTransport.FileStatus(length: 0, fileId: 2),
                    "length" => WebHdfsTestTransport.FileStatus(length: 1, fileId: 1),
                    "mtime" => WebHdfsTestTransport.FileStatus(
                        length: 0,
                        fileId: 1,
                        modificationTime: WebHdfsTestTransport.ModificationTime + 1),
                    "kind" => WebHdfsTestTransport.FileStatus("DIRECTORY", length: 0, fileId: 1),
                    "creation" => WebHdfsTestTransport.FileStatus(length: 0),
                    "deletion" => Missing(),
                    _ => throw new ArgumentException("Unknown fixture change.", nameof(change)),
                };
            });
            using var provider = CreateProvider(transport);
            var token = provider.Watch("/sub/../file");

            Assert.True(token.ActiveChangeCallbacks);
            Assert.Single(transport.RequestUris);
            var invoked = new TaskCompletionSource<bool>(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var registration = token.RegisterChangeCallback(
                _ => invoked.TrySetResult(token.HasChanged), null);

            Assert.True(await invoked.Task.WaitAsync(TestTimeout));
            Assert.True(token.HasChanged);
            Assert.Equal(
                ExactWatchOperationTargets,
                transport.RequestUris.Select(uri => uri.PathAndQuery));
        }

        [Fact]
        public async Task ReadingHasChangedPollsWithoutACallbackRegistration()
        {
            int requests = 0;
            using var transport = new WebHdfsTestTransport(
                _ => WebHdfsTestTransport.FileStatus(fileId: Interlocked.Increment(ref requests)));
            using var provider = CreateProvider(transport);
            var token = provider.Watch("file");
            Assert.Single(transport.RequestUris);

            Assert.True(
                await Task.Run(() => SpinWait.SpinUntil(() => token.HasChanged, TestTimeout)));
            Assert.True(token.HasChanged);
            Assert.Equal(2, transport.RequestUris.Length);
        }

        [Fact]
        public async Task InitialOutageLatchesOnlyAfterTheFirstHealthyObservation()
        {
            int requests = 0;
            var recoveryRequest = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var releaseRecovery = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var transport = new WebHdfsTestTransport(async (_, cancellationToken) =>
            {
                if (Interlocked.Increment(ref requests) <= 2)
                {
                    return Fault();
                }

                recoveryRequest.TrySetResult();
                await releaseRecovery.Task.WaitAsync(TestTimeout, cancellationToken);
                return Missing();
            });
            using var provider = CreateProvider(transport);
            var token = provider.Watch("unavailable");
            Assert.Single(transport.RequestUris);
            var callback = new TaskCompletionSource<bool>(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var registration = token.RegisterChangeCallback(
                _ => callback.TrySetResult(token.HasChanged), null);

            await recoveryRequest.Task.WaitAsync(TestTimeout);
            Assert.False(callback.Task.IsCompleted);
            releaseRecovery.SetResult();
            Assert.True(await callback.Task.WaitAsync(TestTimeout));
            Assert.Equal(3, transport.RequestUris.Length);
        }

        [Fact]
        public async Task MidWatchOutagePreservesBaselineThroughAnUnchangedRecovery()
        {
            int requests = 0;
            var mutationRequest = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var releaseMutation = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var transport = new WebHdfsTestTransport(async (_, cancellationToken) =>
            {
                switch (Interlocked.Increment(ref requests))
                {
                    case 1:
                    case 3:
                        return WebHdfsTestTransport.FileStatus(length: 1);
                    case 2:
                        return Fault();
                    default:
                        mutationRequest.TrySetResult();
                        await releaseMutation.Task.WaitAsync(TestTimeout, cancellationToken);
                        return WebHdfsTestTransport.FileStatus(length: 2);
                }
            });
            using var provider = CreateProvider(transport);
            var token = provider.Watch("file");
            var callback = new TaskCompletionSource<bool>(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var registration = token.RegisterChangeCallback(
                _ => callback.TrySetResult(token.HasChanged), null);

            await mutationRequest.Task.WaitAsync(TestTimeout);
            Assert.False(callback.Task.IsCompleted);
            releaseMutation.SetResult();
            Assert.True(await callback.Task.WaitAsync(TestTimeout));
            Assert.Equal(4, transport.RequestUris.Length);
        }

        [Fact]
        public async Task FlatWatchIgnoresCaseDistinctAndNonfileChangesAndListingOrder()
        {
            int requests = 0;
            var mutationRequest = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var releaseMutation = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var firstFile = WebHdfsTestTransport.StatusEntry("a1", length: 1);
            var secondFile = WebHdfsTestTransport.StatusEntry("a2", length: 1);
            using var transport = new WebHdfsTestTransport(async (_, cancellationToken) =>
            {
                switch (Interlocked.Increment(ref requests))
                {
                    case 1:
                        return WebHdfsTestTransport.ListStatus(
                            firstFile,
                            secondFile,
                            WebHdfsTestTransport.StatusEntry("A.txt", length: 1),
                            WebHdfsTestTransport.StatusEntry("adir", "DIRECTORY", 0),
                            WebHdfsTestTransport.StatusEntry("alink", "SYMLINK", 0));
                    case 2:
                        return WebHdfsTestTransport.ListStatus(
                            secondFile,
                            firstFile,
                            WebHdfsTestTransport.StatusEntry("A.txt", length: 2));
                    default:
                        mutationRequest.TrySetResult();
                        await releaseMutation.Task.WaitAsync(TestTimeout, cancellationToken);
                        return WebHdfsTestTransport.ListStatus(
                            firstFile, WebHdfsTestTransport.StatusEntry("a2", length: 2));
                }
            });
            using var provider = CreateProvider(transport);
            var token = provider.Watch("sub/a*");
            var callback = new TaskCompletionSource<bool>(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var registration = token.RegisterChangeCallback(
                _ => callback.TrySetResult(token.HasChanged), null);

            await mutationRequest.Task.WaitAsync(TestTimeout);
            Assert.False(callback.Task.IsCompleted);
            releaseMutation.SetResult();
            Assert.True(await callback.Task.WaitAsync(TestTimeout));
            var requestsMade = transport.RequestUris;
            Assert.Equal(3, requestsMade.Length);
            Assert.All(
                requestsMade,
                uri => Assert.Equal("/webhdfs/v1/app/sub?op=LISTSTATUS", uri.PathAndQuery));
        }

        [Fact]
        public async Task StarDotStarMatchesExtensionlessFileButNeverTheListTargetFile()
        {
            int requests = 0;
            var mutationRequest = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var releaseMutation = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var transport = new WebHdfsTestTransport(async (_, cancellationToken) =>
            {
                switch (Interlocked.Increment(ref requests))
                {
                    case 1:
                        return WebHdfsTestTransport.ListStatus(
                            WebHdfsTestTransport.StatusEntry(string.Empty, length: 1));
                    case 2:
                        return WebHdfsTestTransport.ListStatus(
                            WebHdfsTestTransport.StatusEntry(string.Empty, length: 2));
                    case 3:
                        return WebHdfsTestTransport.ListStatus();
                    default:
                        mutationRequest.TrySetResult();
                        await releaseMutation.Task.WaitAsync(TestTimeout, cancellationToken);
                        return WebHdfsTestTransport.ListStatus(
                            WebHdfsTestTransport.StatusEntry("extensionless"));
                }
            });
            using var provider = CreateProvider(transport);
            var token = provider.Watch("sub/*.*");
            var callback = new TaskCompletionSource<bool>(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var registration = token.RegisterChangeCallback(
                _ => callback.TrySetResult(token.HasChanged), null);

            await mutationRequest.Task.WaitAsync(TestTimeout);
            Assert.False(callback.Task.IsCompleted);
            releaseMutation.SetResult();
            Assert.True(await callback.Task.WaitAsync(TestTimeout));
            var requestsMade = transport.RequestUris;
            Assert.Equal(4, requestsMade.Length);
            Assert.All(
                requestsMade,
                uri => Assert.Equal("/webhdfs/v1/app/sub?op=LISTSTATUS", uri.PathAndQuery));
        }

        [Fact]
        public async Task SuccessorRegistrationKeepsIndependentCallbacksOnThePriorToken()
        {
            int fileId = 1;
            int generations = 0;
            int repeatingInvocations = 0;
            int independentInvocations = 0;
            int disposedInvocations = 0;
            IChangeToken? prior = null;
            var successorProduced = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var secondChange = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var priorInvoked = new TaskCompletionSource<(bool Latched, object? State)>(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var transport = new WebHdfsTestTransport(
                _ => WebHdfsTestTransport.FileStatus(fileId: Volatile.Read(ref fileId)));
            using var provider = CreateProvider(transport);
            using var repeated = ChangeToken.OnChange(
                () =>
                {
                    var generation = provider.Watch("file");
                    switch (Interlocked.Increment(ref generations))
                    {
                        case 1:
                            prior = generation;
                            break;
                        case 2:
                            successorProduced.TrySetResult();
                            break;
                    }

                    return generation;
                },
                () =>
                {
                    if (Interlocked.Increment(ref repeatingInvocations) == 2)
                    {
                        secondChange.TrySetResult();
                    }
                });

            var token = Assert.IsAssignableFrom<IChangeToken>(prior);
            var registrationState = new object();
            using var independent = token.RegisterChangeCallback(
                state =>
                {
                    Interlocked.Increment(ref independentInvocations);
                    priorInvoked.TrySetResult((token.HasChanged, state));
                },
                registrationState);
            using var disposed = token.RegisterChangeCallback(
                _ => Interlocked.Increment(ref disposedInvocations), null);
            disposed.Dispose();
            Volatile.Write(ref fileId, 2);

            await successorProduced.Task.WaitAsync(TestTimeout);
            var result = await priorInvoked.Task.WaitAsync(TestTimeout);
            Assert.True(result.Latched);
            Assert.Same(registrationState, result.State);
            Volatile.Write(ref fileId, 3);
            await secondChange.Task.WaitAsync(TestTimeout);

            Assert.True(token.HasChanged);
            Assert.Equal(1, Volatile.Read(ref independentInvocations));
            Assert.Equal(0, Volatile.Read(ref disposedInvocations));
            Assert.Equal(2, Volatile.Read(ref repeatingInvocations));
        }

        [Fact]
        public async Task DisposingProviderStopsUnchangedTokensAndPreservesLatchedCallbacks()
        {
            int requests = 0;
            using var transport = new WebHdfsTestTransport(
                _ => WebHdfsTestTransport.FileStatus(fileId: Interlocked.Increment(ref requests)));
            using var provider = CreateProvider(transport);
            var latched = provider.Watch("file");
            var callback = new TaskCompletionSource<bool>(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var active = latched.RegisterChangeCallback(
                _ => callback.TrySetResult(latched.HasChanged), null);
            Assert.True(await callback.Task.WaitAsync(TestTimeout));

            var pending = provider.Watch("other", TimeSpan.FromHours(1));
            int lateInvocations = 0;
            using var pendingRegistration = pending.RegisterChangeCallback(
                _ => lateInvocations++, null);
            provider.Dispose();
            using var late = latched.RegisterChangeCallback(
                _ =>
                {
                    Assert.True(latched.HasChanged);
                    lateInvocations++;
                },
                null);
            using var stopped = pending.RegisterChangeCallback(_ => lateInvocations++, null);

            Assert.Equal(1, lateInvocations);
            Assert.False(pending.HasChanged);
            Assert.Same(NullChangeToken.Singleton, provider.Watch("file"));
            Assert.Equal(3, transport.RequestUris.Length);
        }

        [Fact]
        public async Task DisposingProviderPreventsAnInFlightObservationFromLatching()
        {
            int requests = 0;
            var pollStarted = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            var releasePoll = new TaskCompletionSource(
                TaskCreationOptions.RunContinuationsAsynchronously);
            using var transport = new WebHdfsTestTransport(async (_, cancellationToken) =>
            {
                int request = Interlocked.Increment(ref requests);
                if (request == 2)
                {
                    pollStarted.TrySetResult();
                    await releasePoll.Task.WaitAsync(cancellationToken);
                }

                return WebHdfsTestTransport.FileStatus(fileId: request);
            });
            using var client = new HttpClient(transport, disposeHandler: false);
            using var provider = new WebHdfsFileProvider(
                NameNodeUri, "/app", PollingInterval, client);
            var token = provider.Watch("file");
            var reader = Task.Run(() =>
            {
                bool changed = false;
                bool completed = SpinWait.SpinUntil(
                    () =>
                    {
                        changed = token.HasChanged;
                        return pollStarted.Task.IsCompleted || changed;
                    },
                    TestTimeout);
                return (Completed: completed, Changed: changed);
            });

            try
            {
                await pollStarted.Task.WaitAsync(TestTimeout);
                await Task.Run(provider.Dispose).WaitAsync(TestTimeout);
            }
            finally
            {
                releasePoll.TrySetResult();
            }

            var result = await reader.WaitAsync(TestTimeout);
            Assert.True(result.Completed);
            Assert.False(result.Changed);
            Assert.False(token.HasChanged);
            Assert.Equal(2, transport.RequestUris.Length);
        }

        private static WebHdfsFileProvider CreateProvider(HttpMessageHandler transport)
        {
            return new WebHdfsFileProvider(
                NameNodeUri, "/app", PollingInterval, transport, disposeHandler: false);
        }

        private static HttpResponseMessage Fault()
        {
            return WebHdfsTestTransport.Error(
                HttpStatusCode.ServiceUnavailable, "IOException", "Temporarily unavailable");
        }

        private static HttpResponseMessage Missing()
        {
            return WebHdfsTestTransport.Error(
                HttpStatusCode.NotFound, "FileNotFoundException", "Missing");
        }
    }
}
