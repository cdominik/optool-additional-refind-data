#!/usr/bin/perl

# Write the file lnk_index.txt, the list of all published lnk files in
# this repository, each with the key under which optool and its
# command line completion know it.
#
# Usage:   ./make_index.pl          write lnk_index.txt
#          ./make_index.pl -n       only check, and print the index
#
# Run this in the top directory of the repository whenever lnk files
# were added, renamed, or removed, and commit the result.
#
# The key is derived from the file name.  File names look like
#
#     MATERIAL[-DETAILS]-AuthorYEAR.lnk
#
# and the key puts the paper first, so that all data from one paper
# sorts and completes together, and a key can never be equal to the key
# of a material built into optool:
#
#     pyr-mg70-e30-T100K-Demyk2022.lnk    ->  demyk2022-pyr-mg70-e30-T100K
#     Calcite-Epara-T300K-Posch2007.lnk   ->  posch2007-calcite-epara-T300K
#     co:ch4=20:1-T010K-Hudgins1993.lnk   ->  hudgins1993-co+ch4-20_1-T010K
#
# The rules are:
# - Everything is lower case, only the temperature is written as T010K.
# - In ice mixtures, the components are joined with "+" and the numbers
#   of the mixing ratio with "_".  The characters ":" and "=" in the
#   file names are word separators for the completion in bash, and
#   they are awkward in a URL.
#
#
# The third column of the index is a version of the file, the first
# 12 characters of the hash that git has for its content.  With it,
# "optool -update-data" finds out which of the files that someone has
# downloaded earlier have changed, and gets these again.  So run this
# script also after changing the content of an lnk file.
#
# Only files that are tracked by git are listed, so files that you
# have made for yourself, for example with demyk_interpolate.py, do
# not get into the index.  Directories with names starting in AA_ are
# not published.  When the same file name occurs several times, the
# files must be identical, and the one highest up in the tree is
# listed.

use strict;
use warnings;
use File::Compare;

my $indexfile = "lnk_index.txt";
my $dryrun    = (@ARGV and $ARGV[0] eq "-n");

die "Run this in the top directory of the data repository\n"
  unless -e "bib.bib" and -d "AA_INGESTED";

# Find the lnk files
my @files = grep { not /^AA_/ and -f } split /\0/, `git ls-files -z -- '*.lnk'`;
die "Cannot get the list of files from git\n" if $? != 0 or not @files;

# Files higher up in the tree first, then by name
@files = sort { ($a =~ tr{/}{}) <=> ($b =~ tr{/}{}) or $a cmp $b } @files;

my (%path,@errors,@notes);
foreach my $file (@files) {
  my $key = file2key($file);
  if (not defined $key) {
    push @errors, "Name does not end in -AuthorYEAR.lnk, or has strange characters: $file";
  } elsif (not exists $path{$key}) {
    $path{$key} = $file;
  } elsif (compare($file,$path{$key}) == 0) {
    push @notes, "Identical copy of $path{$key}, not listed: $file";
  } else {
    push @errors, "Key $key: $file differs from $path{$key}";
  }
}

print STDERR "NOTE:  $_\n" foreach @notes;
if (@errors) {
  print STDERR "ERROR: $_\n" foreach @errors;
  die "No index written.\n";
}

# Sort by paper, then material, with the numbers in numerical order
my @keys = sort { natkey($a) cmp natkey($b) } keys %path;
my $width = 0;
foreach (@keys) { $width = length if length > $width }

my $index = "# Index of the lnk files in optool-additional-refind-data\n"
          . "# Written by make_index.pl, do not edit.\n"
          . "# KEY  PATH  VERSION\n";
$index .= sprintf("%-${width}s  %s  %s\n",$_,$path{$_},version($path{$_})) foreach @keys;

if ($dryrun) {
  print $index;
} else {
  open(my $fh,">",$indexfile) or die "Cannot write $indexfile: $!\n";
  print $fh $index;
  close $fh;
}
my %papers = map { (split /-/)[0] => 1 } @keys;
printf STDERR "%d keys from %d papers%s\n", scalar(@keys), scalar(keys %papers),
  $dryrun ? "" : ", written to $indexfile";

# -------------------------------------------------------------
sub file2key {
  # Make the key from the path of an lnk file.
  my ($name) = $_[0] =~ m{([^/]+)\.lnk$};
  return undef unless $name =~ /^(.+)-([A-Z][A-Za-z]*[0-9]{4}[a-z]?)$/;
  my ($mat,$paper) = ($1,$2);
  # Ice mixtures:  h2o:ch4=20:1  ->  h2o+ch4-20_1
  if ($mat =~ /^([^=]+)=([0-9:.]+)(.*)$/) {
    my ($comp,$ratio,$rest) = ($1,$2,$3);
    $comp  =~ s/:/+/g;
    $ratio =~ s/:/_/g;
    $mat = "$comp-$ratio$rest";
  }
  $mat = lc $mat;
  # Temperature, also for the few files that have 010K instead of T010K
  $mat =~ s/(^|-)t?([0-9]+)k(?=-|$)/$1T$2K/g;
  my $key = lc($paper) . "-" . $mat;
  return undef unless $key =~ /^[-+_.a-zA-Z0-9]+$/;
  return $key;
}

sub version {
  # The version of a file: the start of the hash that git computes
  # for its content, as it is in the working directory.
  my $file = shift;
  open(my $git,"-|","git","hash-object","--",$file) or die "Cannot run git: $!\n";
  my $hash = <$git>;
  close $git;
  die "Cannot get the hash of $file from git\n"
    unless defined $hash and $hash =~ /^([0-9a-f]{12})[0-9a-f]+$/;
  return $1;
}

sub natkey {
  # Sort key that puts numbers into numerical order
  my $k = shift;
  $k =~ s/([0-9]+)/sprintf("%06d",$1)/ge;
  return $k;
}
