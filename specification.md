I want a program to generate certificates of achievement for students. It accepts as input a blank certificate template and a text file with one name per line. The output is a single PDF with one certificate per page with a name rendered on it. Requirements:

- Write the program in python 3
- Use venv for the environment. Set it up if it isn't already.
- One page per certificate
- One name per certificate
- Name is centered horizontally
- Some of the names are quite long. Use the specified font size where it fits. Reduce the font size as needed to maintain the margin. Keep it vertically at the specified centerline offset.
- Parameters
    - --input, -i: the text file of names. Use a hyphen to represent stdin. Default is stdin
    - --output, -o: the output pdf file. add the ".pdf" extension automaticallyh if it is not supplied. Use a hyphen to represent stdout. Default is certificates.pdf
    - --template, -t: the template one page PDF. Default is template.pdf
    - --font, -f: the font to use for names. Default is Times New Roman.
    - --size, -s: the font size in points. Default is 36
    - --vertical, -v: the offset from the top of the page to the centerline of the rendered name.
    - --margin, -m: the left and right margins to maintain when the name is rendered. In inches. Default is 1.5 inches.
    - --help, -h: help page describing the parameters and basic operation, with a few examples
