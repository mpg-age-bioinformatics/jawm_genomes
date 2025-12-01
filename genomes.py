import jawm
import os

from ftplib import FTP

AGEPY_IMAGE="mpgagebioinformatics/agepy:7c412ae"

def get_latest_ensembl_release(organism: str = None):
    """
    Connect to ftp://ftp.ensembl.org/pub/
    Detect the latest Ensembl release (e.g. 'release-112').
    
    If `organism` is provided (e.g. 'homo_sapiens'),
    checks whether that organism exists inside the latest release
    under the 'fasta' directory and returns both the release and
    a boolean indicating availability.
    """

    ftp_server = "ftp.ensembl.org"
    base_dir = "/pub/"

    # connect anonymously
    ftp = FTP(ftp_server)
    ftp.login()

    # list directories in /pub/
    ftp.cwd(base_dir)
    entries = ftp.nlst()

    # extract release directories: release-110, release-111, ...
    releases = []
    for e in entries:
        if e.startswith("release-"):
            try:
                num = int(e.split("-")[1])
                releases.append((num, e))
            except ValueError:
                pass

    if not releases:
        raise RuntimeError("No Ensembl releases found on FTP server.")

    # find highest release number
    latest_num, latest_name = max(releases, key=lambda x: x[0])

    # if organism is not requested, return the latest release
    if organism is None:
        ftp.quit()
        return latest_name.split("release-")[1]

    # check if organism folder exists in this release (e.g. /pub/release-112/fasta/homo_sapiens/)
    check_path = f"{base_dir}{latest_name}/fasta/"
    ftp.cwd(check_path)
    fasta_entries = ftp.nlst()

    organism_available = organism.lower() in [x.lower() for x in fasta_entries]

    ftp.quit()
    return latest_name.split("release-")[0] , organism_available

def check_primary_assembly_exists(organism: str, release: int):
    """
    Checks whether a file ending with 'primary_assembly.fa.gz'
    exists for the given organism and release on the Ensembl FTP server.

    Example path:
      ftp://ftp.ensembl.org/pub/release-115/fasta/drosophila_melanogaster/dna/

    Returns:
        primary_assembly  – if such a file exists
        toplelvel – otherwise
    """

    ftp_server = "ftp.ensembl.org"
    base_path = f"/pub/release-{release}/fasta/{organism}/dna/"

    ftp = FTP(ftp_server)
    ftp.login()  # anonymous login

    try:
        ftp.cwd(base_path)
    except Exception:
        ftp.quit()
        return False  # folder doesn't exist → organism or release may not be present

    # Get directory listing
    try:
        files = ftp.nlst()
    except Exception:
        ftp.quit()
        return False

    ftp.quit()

    if any(f.endswith("primary_assembly.fa.gz") for f in files) :
        return "primary_assembly"
    else:
        return "toplevel"

genomes_list=jawm.Process( 
    name="genomes_list",
    script="""#!/bin/bash
genomes {{extra_args}}
""",
    container=AGEPY_IMAGE,
    # here you can describe your variables
    desc={
        "extra_args": "",
    } 
)

download_gtf=jawm.Process( 
    name="download_gtf",
    when=lambda p: not os.path.isfile( os.path.join( p.var["output_folder"] , p.var["filename"].split( ".gz" )[0]   )  ) ,
    script="""#!/bin/bash
genomes gtf --organism {{organism}} --release {{release}} --dest {{output_folder}} --filename {{filename}} {{extra_args}}
cd {{output_folder}} 
unpigz {{filename}}
grep -v -i 'biotype "rRNA' {{organism}}.{{release}}.gtf | grep -v -i "Mt_rRNA" | grep -v -i srrna > {{organism}}.{{release}}.no.rRNA.gtf
""",
    container=AGEPY_IMAGE,
    var={
        "extra_args":"",
        "release":"last"
        },
    # here you can describe your variables
    desc={
        "organism": "An organism as listed in AGEpy, genones organisms (eg. homo_sapiens)",
        "release":"A release number as listed in AGEpy genomes release (eg. 115)  or 'last'", 
        "output_folder":"Folder for output.", # the prefix "mk." leads to the creation of this folder and volume mapping if you are using containers
        "filename":""
    } 
)

download_dna=jawm.Process( 
    name="download_dna",
    when=lambda p: not os.path.isfile( os.path.join( p.var["output_folder"] , p.var["filename"].split( ".gz" )[0]   )  ) ,
    script="""#!/bin/bash
genomes dna --organism {{organism}} --release {{release}} --seq-type {{seq_type}} --dest {{output_folder}} --filename {{filename}} {{extra_args}}
cd {{output_folder}} 
unpigz {{filename}}
fasta="{{filename}}" 
ln -s ./${fasta%.gz} {{organism}}.{{release}}.fa
""",
    container=AGEPY_IMAGE,
    var={
        "extra_args":"",
        "release":"last"
        },    # here you can describe your variables
    desc={
        "organism": "An organism as listed in AGEpy, genones organisms (eg. homo_sapiens)",
        "release":"A release number as listed in AGEpy genomes release (eg. 115)  or 'last'",
        "seq_type": "toplevel or primary_assembly",
        "output_folder":"Folder for output.", # the prefix "mk." leads to the creation of this folder and volume mapping if you are using containers
        "filename":""
    } 
)


if __name__ == "__main__":
    import sys
    from jawm.utils import workflow, load_modules

    workflows, var, args, unknown_args = jawm.utils.parse_arguments( [ "main", "genomes", "releases", "organisms", "test" ] )

    if workflow( [ "releases" ], workflows ) :
        genomes_list_=genomes_list.clone()
        genomes_list_["extra_args"] = "releases"
        genomes_list_.execute()
        jawm.Process.wait(genomes_list_.hash)
        print(genomes_list_.get_output())

    if workflow( [ "organisms" ], workflows ) :
        genomes_list_=genomes_list.clone()
        genomes_list_["extra_args"] = "organisms"
        genomes_list_.execute()
        jawm.Process.wait(genomes_list_.hash)
        print(genomes_list_.get_output())

    if workflow( [ "releases", "organisms" ], workflows ) :
        sys.exit()

    if workflow( [ "main", "genomes", "test" ], workflows ) :

        # execute process
        download_gtf.var["filename"] = download_gtf.var["organism"] + "." + str(download_gtf.var["release"]) + ".gtf.gz"
        download_gtf.execute()

        download_dna.var["filename"] = download_dna.var["organism"] + "." + str(download_dna.var["release"]) + "." + download_dna.var["seq_type"] + ".dna.fa.gz"
        download_dna.execute()

        jawm.Process.wait( [ download_gtf.hash, download_dna.hash ]  )
        print(download_gtf.get_output())
        print(download_dna.get_output())


    if workflow( "test", workflows ) :

        # for the test workflow we also do something more (just for genomes)
        print("Test completed.")

    sys.exit(0)
