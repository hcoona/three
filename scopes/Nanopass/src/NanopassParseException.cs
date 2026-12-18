// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;
using System.Globalization;

namespace Hcoona.Nanopass;

/// <summary>
/// Represents an error encountered while reading an S-expression or parsing a Nanopass language
/// form.
/// </summary>
public sealed class NanopassParseException : NanopassException
{
    /// <summary>
    /// Initializes a new instance of the <see cref="NanopassParseException"/> class.
    /// </summary>
    public NanopassParseException()
    {
    }

    /// <summary>
    /// Initializes a new instance of the <see cref="NanopassParseException"/> class with a
    /// specified error message.
    /// </summary>
    /// <param name="message">The message that describes the parse error.</param>
    public NanopassParseException(string? message)
        : base(message)
    {
    }

    /// <summary>
    /// Initializes a new instance of the <see cref="NanopassParseException"/> class with a
    /// specified error message and inner exception.
    /// </summary>
    /// <param name="message">The message that describes the parse error.</param>
    /// <param name="innerException">The exception that caused the current exception.</param>
    public NanopassParseException(string? message, Exception? innerException)
        : base(message, innerException)
    {
    }

    /// <summary>
    /// Initializes a new instance of the <see cref="NanopassParseException"/> class with a
    /// specified error message and zero-based input offset.
    /// </summary>
    /// <param name="message">The message that describes the parse error.</param>
    /// <param name="offset">
    /// The zero-based character offset in the input where parsing failed.
    /// </param>
    public NanopassParseException(string message, int offset)
        : base(string.Create(CultureInfo.InvariantCulture, $"{message} (offset {offset})."))
    {
        this.Offset = offset;
    }

    /// <summary>
    /// Gets the zero-based character offset in the input, if available.
    /// </summary>
    public int? Offset { get; }
}
