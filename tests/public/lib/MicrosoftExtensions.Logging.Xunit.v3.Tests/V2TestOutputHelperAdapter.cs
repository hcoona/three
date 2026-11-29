// Copyright (c) 2022 Zhang Shuai<zhangshuai.ustc@gmail.com>.
// All rights reserved.
//
// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using IV2TestOutputHelper = Xunit.Abstractions.ITestOutputHelper;
using IV3TestOutputHelper = Xunit.ITestOutputHelper;

namespace Microsoft.Extensions.Logging.Xunit.Tests
{
    internal sealed class V2TestOutputHelperAdapter(
        IV3TestOutputHelper v3TestOutputHelper)
        : IV2TestOutputHelper
    {
        public void WriteLine(string message)
        {
            v3TestOutputHelper.WriteLine(message);
        }

        public void WriteLine(string format, params object[] args)
        {
            v3TestOutputHelper.WriteLine(format, args);
        }
    }
}
