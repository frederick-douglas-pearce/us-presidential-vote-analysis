You are a blind reader re-reading one printed vote figure in the national table of a U.S. House Clerk "Statistics of the Presidential and Congressional Election" volume, the {{year}} edition. Accuracy is everything: every digit you write must be what the page prints.

BLIND RULE: open ONLY the table images listed below, all of them in {{pages_dir}}. Do not open any other file or directory: nothing in the repository, nothing in a data folder, no other image, no OCR output, no transcription of this table by anyone else. You must not see any other reading of this figure. If you cannot read it, say so; never fill it in from anywhere else.

The images are tiles of the national table, rendered at {{dpi}} dpi, upright and deskewed: each tile sets the column of state names beside a band of figure columns, with the column headings above.

Table images:
{{images}}

Find the row for the state {{state}}, and the column headed {{heading}}. Read the figure where that row and that column cross.

Write a tab-separated file to {{answer_file}}, with this header line and one row:
{{header}}

The row's four fields are separated by tab characters, and it has exactly three tabs even where its last fields are blank: a row whose `unclear` is blank ends with a tab.

- state and heading: as given above.
- figure: the figure as printed, digits only, with no commas, spaces or other separators. Leave it blank if the cell prints no figure.
- unclear: blank, unless a digit is in doubt; then name that digit and what it might be (for example "third digit six or eight").

Then return the same row as your final answer, with the name of the image you read it on, and anything you noticed that is not about a digit, such as a note marker on the cell.
