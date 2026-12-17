// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass;

/// <summary>
/// Exposes introspection metadata for a Nanopass transformation without requiring an instance.
/// </summary>
public interface INanopassPassMetadata
{
    /// <summary>
    /// Gets the descriptor of this transformation.
    /// </summary>
    static abstract PassDescriptor PassDescriptor { get; }
}
