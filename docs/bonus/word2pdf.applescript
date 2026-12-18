-- osascript word2pdf.applescript /abs/in.docx /abs/out.pdf
-- Opens the .docx in Microsoft Word, refreshes any Word TOC field, saves it as PDF and closes it.
-- The document is addressed by its file name, never as "the active document",
-- so another open document can never be exported by mistake.
on run argv
	set inPath to item 1 of argv
	set outPath to item 2 of argv
	set AppleScript's text item delimiters to "/"
	set wanted to last text item of inPath
	set AppleScript's text item delimiters to ""
	with timeout of 300 seconds
		tell application "Microsoft Word"
			open (POSIX file inPath)
			set isOpen to false
			repeat 30 times
				try
					get name of document wanted
					set isOpen to true
					exit repeat
				end try
				delay 1
			end repeat
			if not isOpen then error "Word did not open " & wanted
			try
				repeat with i from 1 to (count of tables of contents of document wanted)
					update (table of contents i of document wanted)
				end repeat
			end try
			save as (document wanted) file name outPath file format format PDF
			delay 1
			try
				close (document wanted) saving no
			end try
		end tell
	end timeout
end run
