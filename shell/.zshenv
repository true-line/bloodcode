# BloodCode starts the shell with ZDOTDIR set to this folder, so this file runs first. It hands
# ZDOTDIR back, runs the user's own .zshenv, and adds marks around each command. zsh then reads the
# user's .zprofile, .zshrc and .zlogin as usual.
#
# The marks are OSC 133: A before a prompt, C before a command's output, D with its exit status, F
# with the folder the shell is in, which is empty when the folder's name has control characters, and P
# with PATH when it is new, which tells BloodCode where the user's programs are. E comes before C and has
# the start of the command line, with line breaks and % written as %0A and %25. I has the shell's process id, once.
# In the person's own terminal L says after each change of the line whether anything is in it, with 1 or 0.
# Each ends with a secret, so that output which merely looks like a mark is not taken for one.
if [[ -n $BLOODCODE_ZDOTDIR ]]; then
  ZDOTDIR=$BLOODCODE_ZDOTDIR
else
  unset ZDOTDIR
fi
unset BLOODCODE_ZDOTDIR
typeset -g _bloodcode_key=$BLOODCODE_MARK _bloodcode_path=
typeset -g _bloodcode_tells=$BLOODCODE_LINE
unset BLOODCODE_MARK BLOODCODE_LINE
[[ -r ${ZDOTDIR:-$HOME}/.zshenv ]] && source ${ZDOTDIR:-$HOME}/.zshenv

if [[ -o interactive && -n $_bloodcode_key ]]; then
  _bloodcode_line() {
    local any=0
    # Keys from before the prompt are not in the line yet.
    [[ -n $PREBUFFER$BUFFER ]] || (( PENDING )) && any=1
    print -rn -- $'\e]133;L;'"$any;$_bloodcode_key"$'\a'
  }
  _bloodcode_precmd() {
    local st=$?
    # Here the person's own settings have been read, which may set up the same hook.
    if [[ -n $_bloodcode_tells ]]; then
      _bloodcode_tells=
      zle -N _bloodcode_line
      autoload -Uz add-zle-hook-widget && add-zle-hook-widget line-init _bloodcode_line && add-zle-hook-widget line-pre-redraw _bloodcode_line
    fi
    [[ -n $_bloodcode_ran ]] && print -rn -- $'\e]133;D;'"$st;$_bloodcode_key"$'\a'
    _bloodcode_ran=
    local folder=$PWD
    [[ $folder == *[[:cntrl:]]* ]] && folder=
    print -rn -- $'\e]133;F;'"$folder;$_bloodcode_key"$'\a'
    if [[ $PATH != $_bloodcode_path && $PATH != *[[:cntrl:]]* ]]; then
      _bloodcode_path=$PATH
      print -rn -- $'\e]133;P;'"$PATH;$_bloodcode_key"$'\a'
    fi
    print -rn -- $'\e]133;A;'"$_bloodcode_key"$'\a'
    return $st
  }
  _bloodcode_preexec() {
    _bloodcode_ran=1
    local line=${${1[1,1000]}//\%/%25}
    line=${line//$'\n'/%0A}
    print -rn -- $'\e]133;E;'"${line//[[:cntrl:]]/ };$_bloodcode_key"$'\a'
    print -rn -- $'\e]133;C;'"$_bloodcode_key"$'\a'
  }
  print -rn -- $'\e]133;I;'"$$;$_bloodcode_key"$'\a'
  typeset -ga precmd_functions preexec_functions
  precmd_functions=(_bloodcode_precmd $precmd_functions)
  preexec_functions+=(_bloodcode_preexec)
fi
