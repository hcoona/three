using GitHub.Copilot;
using GitHub.Copilot.Rpc;
using Microsoft.VisualStudio.TestTools.UnitTesting;

namespace LiteAgensh.Tests;

// Use the journal records of the SDK version shipped with the executable.
#pragma warning disable GHCP001

[TestClass]
public sealed class CopilotJournalTests
{
    private const string Dispatch = "original-dispatch";
    private const string Message = "original-message";
    private static readonly Guid UserId = new("47982a24-17a4-4c0f-8696-c975ce1c7ba0");
    private static readonly Guid ReplyId = new("38f7355c-af95-45cd-9878-0e4dc88598cd");
    private static readonly Guid IdleId = new("ee48aa33-d25b-4284-aa5e-703bc7a4bf06");

    [TestMethod]
    public async Task QualifiesTheOriginalDispatchAcrossJournalPages()
    {
        var cursors = new List<string?>();
        var qualified = await CopilotRuntimeFactory
            .HasOriginalTerminalAsync(
                Dispatch,
                (cursor, _) =>
                {
                    cursors.Add(cursor);
                    return Task.FromResult(
                        cursor is null
                            ? new EventsReadResult
                            {
                                Cursor = "next",
                                HasMore = true,
                                CursorStatus = EventsCursorStatus.Ok,
                                Events = [User(Dispatch)],
                            }
                            : Page(Reply(Message), Idle(ReplyId))
                    );
                },
                CancellationToken.None
            )
            .ConfigureAwait(false);

        Assert.IsTrue(qualified);
        CollectionAssert.AreEqual(new string?[] { null, "next" }, cursors);
    }

    [TestMethod]
    [DataRow("foreign-dispatch", Message)]
    [DataRow(Dispatch, "foreign-message")]
    public async Task ForeignDispatchOrReplyCannotSettleOriginalWork(string dispatch, string origin)
    {
        Assert.IsFalse(
            await QualifyAsync(User(dispatch), Reply(origin), Idle(ReplyId)).ConfigureAwait(false)
        );
    }

    [TestMethod]
    [DataRow(true, false, DisplayName = "A broken parent chain cannot prove settlement")]
    [DataRow(false, true, DisplayName = "An ephemeral idle cannot prove settlement")]
    public async Task RequiresADurableContiguousIdle(bool brokenParent, bool ephemeral)
    {
        var idle = Idle(brokenParent ? UserId : ReplyId, ephemeral);
        var qualified = await QualifyAsync(User(Dispatch), Reply(Message), idle)
            .ConfigureAwait(false);
        Assert.IsFalse(qualified);
    }

    [TestMethod]
    [DataRow(false, DisplayName = "An idle without a response leaves the turn unsettled")]
    [DataRow(true, DisplayName = "An explicit abort can settle a turn without a response")]
    public async Task ADispatchWithoutAResponseNeedsAnExplicitAbort(bool aborted)
    {
        var idle = Idle(UserId);
        idle.Data.Aborted = aborted;
        var qualified = await QualifyAsync(User(Dispatch), idle).ConfigureAwait(false);
        Assert.AreEqual(aborted, qualified);
    }

    [TestMethod]
    public async Task AStillOpenToolPreventsSettlement()
    {
        var tool = new ToolExecutionStartEvent
        {
            Id = new Guid("f4f9111f-f2be-40d3-b177-7591f4f0f582"),
            ParentId = ReplyId,
            Data = new() { ToolCallId = "one-call", ToolName = "read" },
        };
        Assert.IsFalse(
            await QualifyAsync(User(Dispatch), Reply(Message), tool, Idle(tool.Id))
                .ConfigureAwait(false)
        );
    }

    [TestMethod]
    public async Task WorkAfterAQualifiedIdleInvalidatesTheEvidence()
    {
        var late = Reply(Message);
        late.Id = new Guid("8a765587-b01d-4dd4-8dee-c26b20311bca");
        late.ParentId = IdleId;
        Assert.IsFalse(
            await QualifyAsync(User(Dispatch), Reply(Message), Idle(ReplyId), late)
                .ConfigureAwait(false)
        );
    }

    [TestMethod]
    public async Task ARepeatedPageCursorCannotQualifyAnEarlierIdle()
    {
        var first = Page(User(Dispatch), Reply(Message), Idle(ReplyId));
        first.HasMore = true;
        first.Cursor = "repeated";
        var repeat = new EventsReadResult
        {
            HasMore = true,
            Cursor = "repeated",
            CursorStatus = EventsCursorStatus.Ok,
            Events = [],
        };
        var pages = new Queue<EventsReadResult>([first, repeat, Page()]);
        var qualified = await CopilotRuntimeFactory
            .HasOriginalTerminalAsync(
                Dispatch,
                (_, _) => Task.FromResult(pages.Dequeue()),
                CancellationToken.None
            )
            .ConfigureAwait(false);
        Assert.IsFalse(qualified);
        Assert.HasCount(1, pages);
    }

    private static Task<bool> QualifyAsync(params SessionEvent[] events) =>
        CopilotRuntimeFactory.HasOriginalTerminalAsync(
            Dispatch,
            (_, _) => Task.FromResult(Page(events)),
            CancellationToken.None
        );

    private static EventsReadResult Page(params SessionEvent[] events) =>
        new() { CursorStatus = EventsCursorStatus.Ok, Events = events };

    private static UserMessageEvent User(string dispatch) =>
        new()
        {
            Id = UserId,
            Data = new() { ClientTurnId = dispatch, MessageId = Message, Content = "prompt" },
        };

    private static AssistantMessageEvent Reply(string origin) =>
        new()
        {
            Id = ReplyId,
            ParentId = UserId,
            Data = new() { MessageId = "reply", OriginatingMessageId = origin, Content = "done" },
        };

    private static SessionIdleEvent Idle(Guid parent, bool ephemeral = false) =>
        new() { Id = IdleId, ParentId = parent, Ephemeral = ephemeral, Data = new() };
}

#pragma warning restore GHCP001
