# -*- coding:utf-8 -*-

import os


ROOT = os.getcwd()


def show_tree(path, prefix=""):

    files = os.listdir(path)

    files.sort()


    for index, name in enumerate(files):

        full_path = os.path.join(
            path,
            name
        )

        last = index == len(files)-1


        if last:
            line = "└── "
        else:
            line = "├── "


        print(
            prefix + line + name
        )


        if os.path.isdir(full_path):

            if last:
                new_prefix = prefix + "    "
            else:
                new_prefix = prefix + "│   "


            show_tree(
                full_path,
                new_prefix
            )



print(
    "DLT-LAB 项目目录:"
)

print(
    ROOT
)

print()


show_tree(ROOT)