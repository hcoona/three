// Pngcs is a CSharp implementation of PNG binary reader and writer.
// Copyright (C) 2025 Shuai Zhang <zhangshuai.ustc@gmail.com>
//
// Based on original work:
//   Copyright 2012    Hernán J. González    hgonzalez@gmail.com
//   Licensed under the Apache License, Version 2.0
//
//   You should have received a copy of the Apache License 2.0
//   along with the program.
//   If not, see <http://www.apache.org/licenses/LICENSE-2.0>
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY, without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with this program.  If not, see <https://www.gnu.org/licenses/>.

namespace Hjg.Pngcs.Chunks
{
    using System.Diagnostics.CodeAnalysis;
    using Hjg.Pngcs;
    /// <summary>
    /// general class for textual chunks
    /// </summary>
    public abstract class PngChunkTextVar : PngChunkMultiple
    {
        /// <summary>
        /// Text keyword.
        /// </summary>
        protected internal string key; // key/val: only for tEXt. lazy computed
        /// <summary>
        /// Text value.
        /// </summary>
        protected internal string val;

        /// <summary>
        /// Initializes a new instance of the <see cref="PngChunkTextVar"/> class.
        /// </summary>
        /// <param name="id">The chunk type identifier.</param>
        /// <param name="info">The image information.</param>
        protected internal PngChunkTextVar(string id, ImageInfo info)
            : base(id, info)
        {
        }

        // CA1707: Identifiers should not contain underscores
        // Justification: Keep Public API compatibility
#pragma warning disable CA1707
        /// <summary>Standard PNG text keyword for image title or caption.</summary>
        public const string KEY_Title = "Title"; // Short (one line) title or caption for image
        /// <summary>Standard PNG text keyword for the image creator's name.</summary>
        public const string KEY_Author = "Author"; // Name of image's creator
        /// <summary>Standard PNG text keyword for image description.</summary>
        public const string KEY_Description = "Description"; // Description of image (possibly long)
        /// <summary>Standard PNG text keyword for copyright notice.</summary>
        public const string KEY_Copyright = "Copyright"; // Copyright notice
        /// <summary>Standard PNG text keyword for original image creation time.</summary>
        public const string KEY_Creation_Time = "Creation Time"; // Time of original image creation
        /// <summary>Standard PNG text keyword for software used to create the image.</summary>
        public const string KEY_Software = "Software"; // Software used to create the image
        /// <summary>Standard PNG text keyword for legal disclaimer.</summary>
        public const string KEY_Disclaimer = "Disclaimer"; // Legal disclaimer
        /// <summary>Standard PNG text keyword for warning of nature of content.</summary>
        public const string KEY_Warning = "Warning"; // Warning of nature of content
        /// <summary>Standard PNG text keyword for device used to create the image.</summary>
        public const string KEY_Source = "Source"; // Device used to create the image
        /// <summary>Standard PNG text keyword for miscellaneous comment.</summary>
        public const string KEY_Comment = "Comment"; // Miscellaneous comment
#pragma warning restore CA1707

        /// <summary>
        /// Container for standard PNG textual metadata fields.
        /// </summary>
        [SuppressMessage(
            "Design",
            "CA1051:Do not declare visible instance fields",
            Justification = "Allow data class.")]
        public class PngTxtInfo
        {
            /// <summary>Short title or caption for the image.</summary>
            public string title;
            /// <summary>Name of the image's creator.</summary>
            public string author;
            /// <summary>Description of the image.</summary>
            public string description;
            /// <summary>Time of original image creation.</summary>
            public string creation_time;// = (new Date()).toString();
            /// <summary>Software used to create the image.</summary>
            public string software;
            /// <summary>Legal disclaimer.</summary>
            public string disclaimer;
            /// <summary>Warning of nature of content.</summary>
            public string warning;
            /// <summary>Device used to create the image.</summary>
            public string source;
            /// <summary>Miscellaneous comment.</summary>
            public string comment;
        }

        /// <inheritdoc/>
        public override ChunkOrderingConstraint GetOrderingConstraint()
        {
            return ChunkOrderingConstraint.NONE;
        }

        /// <summary>
        /// Gets the text keyword.
        /// </summary>
        /// <returns>The keyword string.</returns>
        public string GetKey()
        {
            return key;
        }

        /// <summary>
        /// Gets the text value.
        /// </summary>
        /// <returns>The text value string.</returns>
        public string GetVal()
        {
            return val;
        }

        /// <summary>
        /// Sets the text keyword and value.
        /// </summary>
        /// <param name="key">The keyword string.</param>
        /// <param name="val">The text value string.</param>
        public void SetKeyVal(string key, string val)
        {
            this.key = key;
            this.val = val;
        }
    }
}
