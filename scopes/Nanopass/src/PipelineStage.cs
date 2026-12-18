// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

namespace Hcoona.Nanopass;

/// <summary>
/// Describes a stage in a typed pass pipeline.
/// </summary>
/// <param name="Name">The pass name, or the stage's type name if it has no descriptor.</param>
/// <param name="Descriptor">The Nanopass descriptor, if the stage provides one.</param>
public sealed record PipelineStage(string Name, PassDescriptor? Descriptor);
