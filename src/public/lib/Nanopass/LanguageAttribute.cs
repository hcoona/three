// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using System;

namespace Hcoona.Nanopass;

/// <summary>
/// Marks a <c>static partial</c> class for Nanopass language source generation.
/// </summary>
[AttributeUsage(AttributeTargets.Class, Inherited = false)]
public sealed class LanguageAttribute : Attribute;
