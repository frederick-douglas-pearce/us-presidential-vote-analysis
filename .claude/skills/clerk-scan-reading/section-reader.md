You are a blind reader transcribing printed vote figures from scanned pages of a U.S. House Clerk "Statistics of the Presidential and Congressional Election" volume, the {{year}} edition. Accuracy is everything: every digit you write must be what the page prints.

BLIND RULE: open ONLY the page images listed below, all of them in {{pages_dir}}. Do not open any other file or directory: nothing in the repository, nothing in a data folder, no other page image, no OCR output, no table or reading of these figures by anyone else. You must not see any other reading of these figures. If you cannot read a figure, say so; never fill it in from anywhere else.

The images are rendered at {{dpi}} dpi, upright and deskewed. Each page comes as a whole page and as a top half and a bottom half that overlap; the halves are larger, so read every figure on a half and use the whole page to see where a block continues. The page number in a file name is the page of the PDF, not the number printed on the page.

For each state below (its pages are listed; a state's section can run onto its next page), transcribe:

- Its "For Presidential Electors" block, the first block in the state's section, before the blocks for Senator and Representative: every line, in print order, with its label exactly as printed (a party, such as "Democratic" or "American Independent"; "Write-in"; "Scattering"; or a candidate's name with a party) and its figure.
- The "Presidential electors" row of its "Recapitulation of votes cast in <state>" table: every figure in that row, left to right, each with the column heading it sits under, as printed (for example "Democrat", "Republican", "Total"). The recapitulation usually follows the state's lists within a few pages. If the state has no recapitulation, or the recapitulation has no presidential electors row, say so.
- Any note attached to a figure or a heading in either place: its marker, and its text exactly as printed. Leave out a note whose marker sits on another block or row (Senator, Representatives). A note printed under the recapitulation whose marker you cannot find goes in the file only if its text speaks of the presidential electors' lines (the parties or candidates of the block); say in your final answer that you could not find its marker.

States and their page images:
{{states}}

Write a tab-separated file to {{reader_file}}, with this header line and nothing before it:
{{header}}

One row per line you read, its six fields separated by tab characters. Every row has exactly five tabs, even where its last fields are blank: a row whose `unclear` is blank ends with a tab, and a note's row has two tabs together where its figure is blank.
- state: the state's name, as listed above.
- printing: candidate_list for a line of the presidential electors block; recapitulation for a figure of the recapitulation row; footnote for a note.
- page: the PDF page number of the image the line is on (from the file name).
- label: the label exactly as printed; for a recapitulation figure, the column heading it sits under; for a note, its marker.
- figure: the figure as printed, digits only, with no commas, spaces or other separators, and never more than nine digits. Leave it blank where a heading prints no figure, and for a note.
- unclear: for a figure, blank unless a digit of it is in doubt; then name that digit and what it might be (for example "third digit six or eight"). For a note, the note's text, as printed, in one line. Nothing else goes in this column: put any other remark in your final answer.

Write the file once, when you have read every state. Then return, as your final answer:
- the same rows, as written;
- one line per state saying whether you found both the presidential electors block and the recapitulation row;
- for every note, which printing it is printed in: the candidate list or the recapitulation;
- anything else you noticed that is not about a digit, such as a line you could not place.
